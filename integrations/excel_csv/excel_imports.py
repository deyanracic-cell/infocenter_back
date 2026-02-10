from sap_hr.models import Store, Node, SaleChannel
from utils.pandas import PandasImportBase, ColumnImport


def is_archive_to_is_active(value):
    result_bool = value in [True, 'Да', ]
    return not result_bool


class StorePandasImport(PandasImportBase):
    uniq_csv_name = 'store_code'
    uniq_field_name = 'store_code'
    model = Store
    save_count = 1000

    COLUMNS = [
        ColumnImport(name='store_code'),
        ColumnImport(name='store_name'),
        ColumnImport(name='store_status'),
        ColumnImport(name='store_email'),
        ColumnImport(name='network_code', method=ColumnImport.get_value_replace),
        ColumnImport(name='cfo_code'),
        ColumnImport(name='mvz_code'),
        ColumnImport(name='mvp_code', method=ColumnImport.get_value_replace),
        ColumnImport(name='distribution_channel_code', method=ColumnImport.get_value_replace),
        ColumnImport(name='node_path'),
        ColumnImport(name='open_date_plan', method=ColumnImport.get_json_data),
        ColumnImport(name='close_date_plan', method=ColumnImport.get_json_data),
        ColumnImport(name='open_date_fact'),
        ColumnImport(name='close_date_fact'),
        ColumnImport(name='is_new_concept'),
    ]


class NodePandasImport(PandasImportBase):
    uniq_csv_name = 'mdm_code'
    uniq_field_name = 'mdm_code'
    model = Node
    save_count = 1000

    COLUMNS = [
        ColumnImport(name='mdm_code'),
        ColumnImport(name='sap_code'),
        ColumnImport(name='name'),
        ColumnImport(name='node_type'),
        ColumnImport(name='path'),
        ColumnImport(name='is_archive'),
    ]


class SaleChannelsPandasImport(PandasImportBase):
    uniq_csv_name = 'MDM_ID'
    uniq_field_name = 'code'
    model = SaleChannel

    COLUMNS = [
        ColumnImport('MDM_ID', model_name='code'),
        ColumnImport('NAME', model_name='name'),
        ColumnImport('PROFILE', model_name='profile'),
        ColumnImport('IS_ARCHIVE', model_name='is_active', method=is_archive_to_is_active),
    ]
