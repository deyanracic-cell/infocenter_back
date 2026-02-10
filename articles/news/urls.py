from django.urls import path

from . import views

app_name = 'news'

urlpatterns = [
    path('', views.NewViewSet.as_view({'get': 'list', 'post': 'create'}), name='list'),
    path('tape/', views.NewTapeViewSet.as_view({'get': 'tape'}), name='tape'),
    path('trash/', views.NewTrashViewSet.as_view({'get': 'trash'}), name='trash'),
    path('<int:pk>/', views.NewViewSet.as_view({'get': 'retrieve', 'put': 'update', 'patch': 'partial_update', 'delete': 'destroy'}), name='manage'),
    path('<int:pk>/like/', views.NewLikeViewSet.as_view({'post': 'like'}), name='like'),
    path('<int:pk>/dislike/', views.NewLikeViewSet.as_view({'post': 'dislike'}), name='dislike'),
    path('<int:pk>/remove_like/', views.NewLikeViewSet.as_view({'post': 'remove_like'}), name='remove_like'),
    path('<int:pk>/remove_dislike/', views.NewLikeViewSet.as_view({'post': 'remove_dislike'}), name='remove_dislike'),
    path('<int:pk>/favourite/', views.NewLikeViewSet.as_view({'post': 'favourite'})),
    path('<int:pk>/remove_favourite/', views.NewLikeViewSet.as_view({'post': 'remove_favourite'})),
    path('<int:pk>/restore_from_trash/', views.NewRestoreFromTrashViewSet.as_view({'put': 'restore_from_trash'}), name='restore_from_trash'),

    path('favourites/', views.NewFavouritesViewSet.as_view({'get': 'list'}), name='favourites_list'),
]
