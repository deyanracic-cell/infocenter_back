
class FixType:
    NONE = 'none'
    UPDATE_ALL_NODE = 'update_all_node'
    CLEAR_CONTROL_LEADERS = 'clear_control_leaders'
    REWORK_CONTROL_LEADERS = 'rework_control_leaders'
    SET_TARGET_LEADERS = 'set_target_leaders'

    CHOICES = (
        (NONE, '---'),
        (UPDATE_ALL_NODE, 'Обновить все структуры'),
        (CLEAR_CONTROL_LEADERS, 'Очистить контрольные файлы выгрузок'),
        (REWORK_CONTROL_LEADERS, 'Запустить обработку контрольных файлов выгрузок'),
        (SET_TARGET_LEADERS, 'Переназначить таргетинг на всех пользователях'),
    )
