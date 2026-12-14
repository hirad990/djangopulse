from django.http import HttpResponse
from django.urls import path


def hello(request, pk=1):
    return HttpResponse("hello")


urlpatterns = [path("hello/<int:pk>/", hello, name="hello")]
