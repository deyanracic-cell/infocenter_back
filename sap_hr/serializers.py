from rest_framework import serializers

from sap_hr.models import EnterpriseStructure, PostGroup


class EnterpriseStructureListSerializer(serializers.ModelSerializer):

    class Meta:
        model = EnterpriseStructure
        fields = (
            'id',
            'name',
            'path',
            'type',
            'sap_code',
            'distribution_channel_code',
        )


class PostGroupListSerializer(serializers.ModelSerializer):

    class Meta:
        model = PostGroup
        fields = (
            'id',
            'name',
            'parent',
            'sort_order',
        )
