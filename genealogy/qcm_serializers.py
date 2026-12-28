# genealogy/qcm_serializers.py
from rest_framework import serializers
from .models import QcmSubmission


class QcmSubmissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = QcmSubmission
        fields = (
            'id', 'submission_id', 'current_level', 'status',
            'data', 'generated_at', 'generated_member_ids',
            'created_at', 'updated_at',
        )
        read_only_fields = (
            'id', 'submission_id', 'status',
            'generated_at', 'generated_member_ids',
            'created_at', 'updated_at',
        )


class QcmSubmitSerializer(serializers.Serializer):
    """Payload attendu pour POST /api/genealogy/qcm/submit/"""
    data = serializers.DictField(required=True)
    family_id = serializers.IntegerField(required=False, allow_null=True)