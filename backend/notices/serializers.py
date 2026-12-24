from rest_framework import serializers
from django.utils import timezone

from .models import Notice, NoticeAudience

AUDIENCE_TARGET = {
    'DEPARTMENT': ('department', 'academics.Department'),
    'SEMESTER': ('semester', 'academics.Semester'),
    'SECTION': ('section', 'academics.Section'),
    'STUDENT': ('user', 'accounts.User'),
    'FACULTY': ('user', 'accounts.User'),
}


def normalize_audience_data(value):
    """
    Multipart forms (what the frontend sends) deliver the audience list as JSON
    text, so each entry may be a string holding a list or an object. Turn all of
    that into a flat list of objects, and check each one points at something real.
    """
    import json
    from django.apps import apps

    items = []
    for entry in value:
        if isinstance(entry, str):
            try:
                entry = json.loads(entry)
            except json.JSONDecodeError:
                raise serializers.ValidationError('Invalid JSON format for audience_data.')
        if isinstance(entry, dict):
            items.append(entry)
        elif isinstance(entry, list):
            items.extend(entry)
        else:
            raise serializers.ValidationError('Each audience must be an object.')

    valid_types = {choice for choice, _ in NoticeAudience.AUDIENCE_TYPE_CHOICES}
    for item in items:
        if not isinstance(item, dict) or item.get('audience_type') not in valid_types:
            raise serializers.ValidationError(
                'Each audience needs an audience_type of: ' + ', '.join(sorted(valid_types)) + '.')
        target = AUDIENCE_TARGET.get(item['audience_type'])
        if target:
            field, model_label = target
            pk = item.get(field)
            if not pk:
                raise serializers.ValidationError(f"A {item['audience_type']} audience needs a '{field}'.")
            model = apps.get_model(model_label)
            try:
                exists = model.objects.filter(pk=pk).exists()
            except (ValueError, TypeError):
                exists = False
            if not exists:
                raise serializers.ValidationError(f"The {field} chosen for a {item['audience_type']} audience does not exist.")
    if not items:
        raise serializers.ValidationError('At least one audience must be specified.')
    return items


def save_audiences(notice, items):
    for item in items:
        NoticeAudience.objects.create(
            notice=notice,
            audience_type=item['audience_type'],
            department_id=item.get('department'),
            semester_id=item.get('semester'),
            section_id=item.get('section'),
            user_id=item.get('user'),
        )


class NoticeAudienceSerializer(serializers.ModelSerializer):
    """Serializer for NoticeAudience."""

    audience_label = serializers.SerializerMethodField()
    department_name = serializers.CharField(
        source='department.name',
        read_only=True
    )
    semester_label = serializers.CharField(
        source='semester.__str__',
        read_only=True
    )
    section_name = serializers.CharField(
        source='section.name',
        read_only=True
    )
    user_name = serializers.CharField(
        source='user.get_full_name',
        read_only=True
    )

    class Meta:
        model = NoticeAudience
        fields = [
            'id', 'audience_type', 'audience_label', 'department',
            'department_name', 'semester', 'semester_label', 'section',
            'section_name', 'user', 'user_name', 'created_at'
        ]
        read_only_fields = [
            'id', 'audience_label', 'department_name', 'semester_label',
            'section_name', 'user_name', 'created_at'
        ]

    def get_audience_label(self, obj):
        """Get human-readable audience label."""
        return str(obj)


class NoticeSerializer(serializers.ModelSerializer):
    """Serializer for Notice listing and creation."""

    created_by_name = serializers.CharField(
        source='created_by.get_full_name',
        read_only=True
    )
    audiences = NoticeAudienceSerializer(many=True, read_only=True)
    audience_data = serializers.ListField(child=serializers.JSONField(), write_only=True, required=False)
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = Notice
        fields = [
            'id', 'title', 'description', 'category', 'content',
            'attachment', 'is_published', 'published_at', 'is_pinned',
            'expires_at', 'is_archived', 'created_by', 'created_by_name',
            'audiences', 'audience_data', 'is_active', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'created_by', 'created_by_name', 'published_at',
            'audiences', 'is_active', 'created_at', 'updated_at'
        ]

    def validate_audience_data(self, value):
        return normalize_audience_data(value)

    def update(self, instance, validated_data):
        """Editing may replace who the notice is for (only when audience_data is sent)."""
        audience_data = validated_data.pop('audience_data', None)
        instance = super().update(instance, validated_data)
        if audience_data is not None:
            instance.audiences.all().delete()
            save_audiences(instance, audience_data)
        return instance

    def validate(self, attrs):
        """Cross-field validation."""
        # Check expiry date
        expires_at = attrs.get('expires_at')
        if expires_at and expires_at <= timezone.now():
            raise serializers.ValidationError({
                'expires_at': 'Expiry date must be in the future.'
            })
        
        return attrs


class NoticeDetailSerializer(NoticeSerializer):
    """Extended serializer for notice detail view."""

    class Meta(NoticeSerializer.Meta):
        pass


class NoticeListSerializer(serializers.ModelSerializer):
    """Simplified serializer for notice listing."""

    created_by_name = serializers.CharField(
        source='created_by.get_full_name',
        read_only=True
    )
    category_display = serializers.CharField(
        source='get_category_display',
        read_only=True
    )

    class Meta:
        model = Notice
        fields = [
            'id', 'title', 'content', 'category', 'category_display', 'is_pinned',
            'is_published', 'published_at', 'expires_at', 'created_by_name', 'is_active', 'created_at'
        ]
        read_only_fields = fields


class NoticeCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating notices with audience targeting."""

    audience_data = serializers.ListField(
        child=serializers.JSONField(),
        write_only=True,
        required=False,
        help_text='List of audience objects: [{"audience_type": "ALL"}, {"audience_type": "DEPARTMENT", "department": 1}, ...]'
    )

    class Meta:
        model = Notice
        fields = [
            'id', 'title', 'description', 'category', 'content',
            'attachment', 'is_published', 'is_pinned', 'expires_at',
            'audience_data'
        ]
        read_only_fields = ['id']

    def validate_audience_data(self, value):
        return normalize_audience_data(value)

    def validate(self, attrs):
        if 'audience_data' not in attrs:
            raise serializers.ValidationError({'audience_data': 'At least one audience must be specified.'})
        expires_at = attrs.get('expires_at')
        if expires_at and expires_at <= timezone.now():
            raise serializers.ValidationError({'expires_at': 'Expiry date must be in the future.'})
        return attrs

    def create(self, validated_data):
        """Create notice with audiences."""
        audience_data = validated_data.pop('audience_data')
        notice = Notice.objects.create(created_by=self.context['request'].user, **validated_data)
        save_audiences(notice, audience_data)
        return notice
