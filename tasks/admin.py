# admin.py

from django.contrib import admin
from django.contrib.auth import get_user_model
User = get_user_model()

from .models import Task

# Register your models here.
@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ["title", "project", "assignee", "deadline"]
    list_filter = ["title", "deadline", "project"]
    ordering = ["title", "-created_at"]
    list_per_page = 10

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        # Check if the foreign key field is the 'manager' field
        if db_field.name == "assignee":
            # Filter choices to only include users with the MANAGER role
            kwargs["queryset"] = User.objects.filter(role="AGENT")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
