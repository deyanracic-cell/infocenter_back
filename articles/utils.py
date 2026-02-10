from articles.models import NewView


def set_new_views(news, user):
    """
    Засчитать просмотры новостей
    """
    if not news:
        return
    NewView.objects.bulk_create(
        [NewView(new_id=item['id'], user=user) for item in news], ignore_conflicts=True,
    )
