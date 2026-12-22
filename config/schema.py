"""Describes the shared error format to Swagger."""

from rest_framework import serializers


class ErrorDetailSerializer(serializers.Serializer):
    code = serializers.CharField()
    message = serializers.CharField()
    details = serializers.DictField()


class ErrorSerializer(serializers.Serializer):
    error = ErrorDetailSerializer()


def errors(*status_codes):
    return dict.fromkeys(status_codes, ErrorSerializer)