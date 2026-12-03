# models.py

from django.db import models

from projects.models import Project
from django.contrib.auth import get_user_model
User = get_user_model()

# Create your models here.
class Task(models.Model):
    class TaskStatus(models.TextChoices):
        pending = "PENDING","PENDING"
        in_progress = "IN_PROGRESS","IN_PROGRESS"
        complete = "COMPLETE","COMPLETE"
    id= models.BigAutoField(primary_key=True)
    project = models.ForeignKey(Project,on_delete=models.CASCADE,related_name="tasks")
    title = models.CharField(max_length=200)
    Description = models.TextField()
    assignee = models.ForeignKey(User,on_delete=models.CASCADE,related_name="tasks")
    deadline = models.DateField()
    Estimated_hours  =models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=15,choices=TaskStatus.choices,default=TaskStatus.pending)
    created_at = models.DateField(auto_now_add=True)
    updated_at = models.DateField(auto_now=True)


    def __str__(self):
        return self.title