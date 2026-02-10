import logging

from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from articles.models import Article
from integrations.filters import ArticleIntegrationListFilter
from integrations.serializers import (
    TSLeaderSerializer, MDMNodesRequestSerializer, MDMWerksRequestSerializer, GetPersDataSerializer, StreamSerializer,
    RunLeaderSerializer, DistributionChannelsRequestSerializer, FixSerializer, MDMNodesRetailChain, MDMNodesType,
    ArticleListIntegrationSerializer
)
from sap_hr.models import Node, Leader
from users.models import User
from utils.views import MultiSerializerViewSet
from .auth import IntegrationAuth
from .choices import FixType
from .models import Stream, StreamType
from .utils import (
    StreamMDMNodes, StreamMDMWerks, StreamLeaders, StreamGetPersData, CreateNewPost, SetPostsAndLeaders,
    StreamDistributionChannels, StreamLeadersProcessing, CreateX5Users
)

stream_logger = logging.getLogger('streams')


class MDMView(MultiSerializerViewSet):
    serializers = {
        'load_nodes': MDMNodesRequestSerializer,
        'load_werks': MDMWerksRequestSerializer,
        'load_channels': DistributionChannelsRequestSerializer,
    }

    authentication_classes = MultiSerializerViewSet.authentication_classes + [IntegrationAuth]

    def load_nodes(self, request, *args, **kwargs):
        """
        Поток: Структур из MDM
        """
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        data = StreamMDMNodes(
            sap_id=serializer.validated_data['retail_chain'],
            node_type=serializer.validated_data['node_type'],
            active_only=serializer.validated_data['active_only'],
        ).run()
        return Response(data)

    def load_werks(self, request, *args, **kwargs):
        """
        Поток: Магазинов из MDM
        """
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        date_from = serializer.validated_data['date_from']
        date_to = serializer.validated_data['date_to']
        result = StreamMDMWerks(
            date_from=date_from.strftime(StreamMDMWerks.FILTER_DATE_FORMAT),
            date_to=date_to.strftime(StreamMDMWerks.FILTER_DATE_FORMAT),
        ).run()
        return Response(result)

    def load_channels(self, request, *args, **kwargs):
        """
        Поток: Каналов сбыта из MDM
        """
        valid_data = self.get_valid_data()
        date_from = valid_data['date_from'].strftime(StreamDistributionChannels.FILTER_DATE_FORMAT)
        date_to = None
        if 'date_to' in valid_data:
            date_to = valid_data['date_to'].strftime(StreamDistributionChannels.FILTER_DATE_FORMAT)
        data = StreamDistributionChannels(date_from=date_from, date_to=date_to).run()
        return Response(data)


class SapHRLeaderView(MultiSerializerViewSet):
    queryset = Leader.objects.none()

    serializers = {
        'leaders': TSLeaderSerializer,
        'streams': StreamSerializer,
        'run_leaders': RunLeaderSerializer,
    }

    authentication_classes = MultiSerializerViewSet.authentication_classes + [IntegrationAuth]

    def leaders(self, request, *args, **kwargs):
        """
        Поток: Руководителей
        """
        return self.streams(is_control=False)

    def control_leaders(self, request, *args, **kwargs):
        """
        Поток: контрольных файлов
        """
        return self.streams(is_control=True)

    def run_leaders(self, request):
        """
        Запуск обработки выгрузки
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        send_code = serializer.validated_data['send_code']
        leaders_data = StreamLeaders(send_code).run()
        return Response(
            dict(
                leaders_data=leaders_data,
                create_new_posts=CreateNewPost().run(),
                set_posts_leaders=SetPostsAndLeaders().run(),
                create_x5_users=CreateX5Users().run(),
            )
        )

    def streams(self, is_control):
        result = self.request.data
        stream_logger.info(f'action:{self.action}:data:{str(self.request.data)[:200]}')
        if not isinstance(result, list):
            result = [result, ]
        Stream.objects.bulk_create([
            Stream(send_code=item['send_code'], stream_type=StreamType.LEADER, json=item, is_control=is_control)
            for item in result
        ], batch_size=10000)
        return Response()


class GetPersDataView(MultiSerializerViewSet):
    serializers = {
        'get_pers_data': GetPersDataSerializer,
    }
    queryset = Node.objects.none()

    def get_pers_data(self, request, *args, **kwargs):
        """
        Поток сотрудников
        """
        serializer = self.get_serializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        data = StreamGetPersData(
            reg_dt=serializer.validated_data['reg_dt'].strftime(StreamGetPersData.FILTER_DATE_FORMAT),
        ).run()
        return Response(data)


class FixView(MultiSerializerViewSet):
    queryset = Node.objects.none()
    serializers = {
        'fix': FixSerializer,
    }

    def fix(self, request, *args, **kwargs):
        valid_data = self.get_valid_data()
        result = {}
        if valid_data['type_fix'] == FixType.UPDATE_ALL_NODE:
            result = self.update_nodes()
        elif valid_data['type_fix'] == FixType.CLEAR_CONTROL_LEADERS:
            result = self.clear_cotrols()
        elif valid_data['type_fix'] == FixType.REWORK_CONTROL_LEADERS:
            result = self.rework_cotrols()
        elif valid_data['type_fix'] == FixType.SET_TARGET_LEADERS:
            result = self.set_target_leaders()
        return Response(result)

    def update_nodes(self):
        result = {}
        for retail_chain in MDMNodesRetailChain.ITEMS:
            for node_type in MDMNodesType.ITEMS:
                for active_only in ['true', 'false']:
                    key = f'{retail_chain}:{node_type}:{active_only}'
                    result[key] = StreamMDMNodes(
                        sap_id=retail_chain,
                        node_type=node_type,
                        active_only=active_only
                    ).run()
        return result

    def clear_cotrols(self):
        qs = Stream.objects.filter(stream_type=StreamType.LEADER, is_done=True)
        return {
            'result': str(qs.update(is_done=False))
        }

    def rework_cotrols(self):
        return StreamLeadersProcessing().run()

    def set_target_leaders(self) -> dict:
        """
        Механизм исправления не обработанных данных
        по целевым подпискам (targets).
        """
        users = User.objects.all()
        return {
            'update_count': users.update_targets(),
        }


class ArticleListIntegrationViewSet(MultiSerializerViewSet):
    queryset = Article.objects.active().published()

    filtersets = {
        'list': ArticleIntegrationListFilter,
    }
    serializers = {
        'list': ArticleListIntegrationSerializer,
    }

    authentication_classes = MultiSerializerViewSet.authentication_classes + [IntegrationAuth]


class HealthCheckViewSet(RetrieveAPIView):
    permission_classes = (AllowAny, )

    def retrieve(self, request, *args, **kwargs):
        return Response({"status": "ok"}, status=200)
