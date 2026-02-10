import random

from django.utils.timezone import now as tz_now


def generate_code():
    """Generate code method."""
    return '%06d' % random.randint(0, 999999)


def file_path(instance, filename):
    """Determine avatar path method."""
    return 'files/%s/%s' % (
        generate_code(),
        filename)


def generate_uniq_code():
    return str(tz_now().timestamp()).replace('.', '')


def get_paths(path: str, depth: int, steplen: int, exclude_self=True):
    """
    Разбивает и собирает все связанные пути
    """
    if not exclude_self:
        depth += 1
    parent_paths = []
    for num in range(1, depth):
        parent_paths.append(path[:steplen * num])
    return parent_paths


def get_parent_paths(path: str, separator: str = '.'):
    paths = []
    nodes = path.split(separator)
    while nodes:
        nodes.pop()
        if nodes:
            paths.append(separator.join(nodes))
    return paths


def update_attr(object_, data, name: str, data_name=None):
    if data_name is None:
        data_name = name
    if not hasattr(object_, name) or data_name not in data:
        return False

    old_value = getattr(object_, name)
    new_value = data[data_name]
    if old_value == new_value:
        return False

    setattr(object_, name, new_value)
    return True


class SerializeTree:
    """
    Сериализация объектов в дерево

    [
        {
            "data": {
                "name": "Категория 001",
                "create_dt": "2021-10-11T17:51:09.908453+03:00",
                "change_dt": "2021-10-11T17:51:09.908476+03:00"
            },
            "id": 10,
            "children": [
                {
                    "data": {
                        "name": "Категория 001-001",
                        "create_dt": "2021-10-11T17:51:09.927855+03:00",
                        "change_dt": "2021-10-11T17:51:09.927872+03:00"
                    },
                    "id": 14,
                    "children": []
                }
            ]
        }
    ]

    """
    def __init__(self, items) -> None:
        super().__init__()
        self.items = items

    def run(self):
        lnk = {}
        branches = []
        for item in self.items:
            newobj = self.get_new_object(item)
            # Запоминаем узлы
            lnk[item.path] = newobj
            # Высчитываем путь родителя
            parentpath = item._get_basepath(item.path, item.depth - 1)
            parentobj = lnk.get(parentpath)
            if parentobj:
                # Если есть родитель. То узел попадает в дочерний элемент родителя
                parentobj['children'].append(newobj)
            else:
                # Если нет родителя. Тогда это начинается новая ветвь
                branches.append(newobj)

        self.sort_children(branches)
        return branches

    def get_new_object(self, item):
        return {
            'id': item.id,
            'data': self.get_data(item),
            'children': [],
        }

    def get_data(self, item):
        return {
            "id": item.id,
            "name": item.name,
            "type": "category",
            "create_dt": item.create_dt,
            "change_dt": item.change_dt,
            "sort_order": item.sort_order,
        }

    def sort_children(self, result):
        for item in result:
            if item['children']:
                item['children'].sort(key=lambda x: x['data']['sort_order'])
                self.sort_children(item['children'])


def set_permissions_to_comment(response, objects_permission_class, user):
    def get_ids_recursion(items):
        """
        Получаем все ид комментариев рекурсивно
        """
        ids = set()
        for item in items:
            ids.add(item['id'])
            if item['comments']:
                ids.update(get_ids_recursion(item['comments']))
        return ids

    def set_permission_recursion(items, permissions):
        """
        Заполняем права во всех комментах
        """
        for item in items:
            item['permissions'] = permissions.get(item['id'], [])
            if item['comments']:
                set_permission_recursion(item['comments'], permissions)

    ids = get_ids_recursion(response.data['results'])
    permissions = objects_permission_class(user=user).get_permissions(ids)
    set_permission_recursion(response.data['results'], permissions)
