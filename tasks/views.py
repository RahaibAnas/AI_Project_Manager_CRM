# views.py

from django.shortcuts import render,get_object_or_404,redirect

from rest_framework.response import Response
from rest_framework import status
from rest_framework.decorators import api_view,permission_classes
from rest_framework.permissions import IsAuthenticated

from .models import Task
from .serializers import TaskSerializer,CustomTaskSerializer
from .permissions import IsAdminOrManagerOnly


# Create your views here.
@api_view(["GET"])
@permission_classes([IsAdminOrManagerOnly])
def tasks_view(request):
    if request.user.role == "ADMIN":
        data = Task.objects.all()
    if request.user.role == "Manager":
        data = Task.objects.filter(project__manager = request.user)
    if data is None:
        return Response(
            {"success": True, "error": "data not found"},
            status=status.HTTP_404_NOT_FOUND,
        )
    serializer = CustomTaskSerializer(data)
    return Response({
        "success":True,
        "data":serializer.data
    },status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def tasks_detail_view(request,pk):
    data = Task.objects.filter(id=pk).first()
    if data is None:
        return Response(
            {"success": True, "error": "data not found"},
            status=status.HTTP_404_NOT_FOUND,
        )
    serializer = CustomTaskSerializer(data)
    return Response({
        "success":True,
        "data":serializer.data
    },status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_tasks_view(request):
    data = None
    if request.user.role in ["AGENT", "MANAGER"]:
        redirect("tasks")
    if request.user.role == "AGENT":
        data = Task.objects.filter(assignee = request.user)
    if data is None:
        return Response(
                {"success": True, "error": "data not found"}, status=status.HTTP_404_NOT_FOUND
            )
    serializer = CustomTaskSerializer(data)
    return Response(
        {"success": True, "data": serializer.data}, status=status.HTTP_200_OK
    )
