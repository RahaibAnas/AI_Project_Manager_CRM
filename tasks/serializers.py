# serialisers.py

from rest_framework import serializers

from .models import Task

class TaskSerializer(serializers.ModelSerializer):
    project= serializers.StringRelatedField()
    assignee = serializers.StringRelatedField()
    class Meta:
        model = Task
        fields = "__all__"
        read_only_fields = ["id",]
        extra_kwargs = {
            "project":{"required":True},
            "title":{"required":True},
            "assignee":{"required":True},
            "deadline":{"required":True},
            "Estimated_hours":{"required":True}
        }


class CustomTaskSerializer(serializers.Serializer):
    project = serializers.CharField()
    title = serializers.CharField()
    assignee = serializers.CharField()
