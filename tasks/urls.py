# urls.py

from django.urls import path

from .views import tasks_view,tasks_detail_view,my_tasks_view

urlpatterns = [
    path("",tasks_view,name="tasks"), 
    path("<int:pk>/",tasks_detail_view,name="tasks_detail"),
    path("my-tasks/",my_tasks_view,),
]