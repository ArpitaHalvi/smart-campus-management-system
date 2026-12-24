from rest_framework import serializers
from django.utils import timezone
from datetime import timedelta

from .models import Assignment, AssignmentSubmission


def _hide_unpublished_result(data, submission):
    """Students see marks and feedback only once faculty have published the result."""
    if not submission.feedback_visible:
        data['marks_obtained'] = None
        data['feedback'] = ''
    return data


class AssignmentSerializer(serializers.ModelSerializer):
    """Serializer for Assignment listing and creation by faculty."""

    created_by_name = serializers.CharField(
        source='created_by.get_full_name',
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
    subject_label = serializers.SerializerMethodField()
    submission_count = serializers.SerializerMethodField()
    is_open = serializers.BooleanField(read_only=True)

    class Meta:
        model = Assignment
        fields = [
            'id', 'title', 'description', 'semester', 'semester_label',
            'section', 'section_name', 'subject', 'subject_label', 'subject_name', 'deadline',
            'max_marks', 'attachment', 'is_published', 'is_archived',
            'allow_resubmission', 'created_by', 'created_by_name',
            'submission_count', 'is_open', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'created_by', 'created_by_name', 'semester_label',
            'section_name', 'subject_label', 'subject_name', 'submission_count', 'created_at', 'updated_at'
        ]

    def get_subject_label(self, obj):
        if obj.subject_id:
            return f'{obj.subject.code} - {obj.subject.name}'
        return obj.subject_name or None

    def validate_attachment(self, value):
        """Instructions may be PDF or Word documents up to 10 MB."""
        if value:
            if value.size > 10 * 1024 * 1024:
                raise serializers.ValidationError('File size must not exceed 10MB.')
            if not value.name.lower().endswith(('.pdf', '.doc', '.docx')):
                raise serializers.ValidationError('File type not allowed. Allowed types: .pdf, .doc, .docx')
        return value

    def get_submission_count(self, obj):
        """Count total submissions for this assignment."""
        return obj.submissions.count()

    def validate_deadline(self, value):
        """Ensure deadline is in the future."""
        if value <= timezone.now():
            raise serializers.ValidationError(
                'Deadline must be in the future.'
            )
        return value

    def validate_max_marks(self, value):
        """Ensure max_marks is positive."""
        if value <= 0:
            raise serializers.ValidationError(
                'Maximum marks must be greater than 0.'
            )
        return value

    def validate(self, attrs):
        """Cross-field validation: the class, and the subject taught to it."""
        instance = self.instance
        semester = attrs.get('semester', instance.semester if instance else None)
        section = attrs.get('section', instance.section if instance else None)
        if semester and section and section.semester and section.semester != semester:
            raise serializers.ValidationError({'section': 'Section must belong to the selected semester.'})

        subject = attrs.get('subject')
        if instance is None and subject is None:
            raise serializers.ValidationError({'subject': 'Choose the subject this assignment is for.'})
        if subject is not None:
            if not subject.is_active:
                raise serializers.ValidationError({'subject': 'This subject is no longer active.'})
            if section and subject.section_id != section.id:
                raise serializers.ValidationError({'subject': 'This subject is not taught to the selected section.'})
            if semester and subject.semester_id != semester.id:
                raise serializers.ValidationError({'subject': 'This subject is not in the selected semester.'})
            request = self.context.get('request')
            if request is not None and request.user.role == 'FACULTY':
                from subjects.models import SubjectAllocation
                if not SubjectAllocation.objects.filter(subject=subject, faculty__user=request.user).exists():
                    raise serializers.ValidationError({'subject': 'You are not allocated to teach this subject.'})
            attrs['subject_name'] = subject.name
        return attrs


class AssignmentDetailSerializer(AssignmentSerializer):
    """Extended serializer for assignment detail view."""

    submission_stats = serializers.SerializerMethodField()

    class Meta(AssignmentSerializer.Meta):
        fields = AssignmentSerializer.Meta.fields + ['submission_stats']

    def get_submission_stats(self, obj):
        """Get submission statistics."""
        return obj.submission_counts()


class AssignmentSubmissionSerializer(serializers.ModelSerializer):
    """Serializer for student submissions."""

    student_name = serializers.CharField(
        source='student.user.get_full_name',
        read_only=True
    )
    enrollment_number = serializers.CharField(
        source='student.enrollment_number',
        read_only=True
    )
    assignment_title = serializers.CharField(
        source='assignment.title',
        read_only=True
    )
    is_late = serializers.SerializerMethodField()
    days_late = serializers.IntegerField(read_only=True)

    class Meta:
        model = AssignmentSubmission
        fields = [
            'id', 'assignment', 'assignment_title', 'student', 'student_name',
            'enrollment_number', 'submission_file', 'submitted_at', 'status',
            'marks_obtained', 'feedback', 'feedback_visible', 'is_late',
            'days_late', 'revised_at', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'status', 'student_name', 'enrollment_number',
            'assignment_title', 'is_late', 'days_late', 'created_at', 'updated_at'
        ]

    def get_is_late(self, obj):
        """Check if submission is late."""
        return obj.status == 'late'

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get('request')
        if request is not None and getattr(request.user, 'role', None) == 'STUDENT':
            _hide_unpublished_result(data, instance)
        return data

    def validate_submission_file(self, value):
        """Validate file type and size."""
        if value:
            # Check file size (max 10MB)
            if value.size > 10 * 1024 * 1024:  # 10MB
                raise serializers.ValidationError(
                    'File size must not exceed 10MB.'
                )
            
            # Check file type
            allowed_extensions = ['.pdf', '.doc', '.docx', '.txt', '.zip']
            file_ext = value.name.lower()
            if not any(file_ext.endswith(ext) for ext in allowed_extensions):
                raise serializers.ValidationError(
                    f'File type not allowed. Allowed types: {", ".join(allowed_extensions)}'
                )
        
        return value

    def validate(self, attrs):
        """Cross-field validation."""
        if self.instance:
            # Allow update only if assignment is open or if feedback visible
            assignment = self.instance.assignment
            if not assignment.is_open:
                if not self.context.get('allow_edit'):
                    raise serializers.ValidationError(
                        'Cannot modify submission after deadline.'
                    )
        
        return attrs


class StudentSubmissionListSerializer(serializers.ModelSerializer):
    """Simplified serializer for student viewing their own submissions."""

    assignment_title = serializers.CharField(
        source='assignment.title',
        read_only=True
    )
    deadline = serializers.DateTimeField(
        source='assignment.deadline',
        read_only=True
    )
    max_marks = serializers.IntegerField(
        source='assignment.max_marks',
        read_only=True
    )
    is_late = serializers.SerializerMethodField()

    class Meta:
        model = AssignmentSubmission
        fields = [
            'id', 'assignment', 'assignment_title', 'deadline', 'max_marks',
            'submitted_at', 'status', 'marks_obtained', 'feedback',
            'feedback_visible', 'is_late'
        ]
        read_only_fields = fields

    def get_is_late(self, obj):
        """Check if submission is late."""
        return obj.status == 'late'

    def to_representation(self, instance):
        return _hide_unpublished_result(super().to_representation(instance), instance)


class SubmissionListForFacultySerializer(serializers.ModelSerializer):
    """Serializer for faculty viewing all submissions for an assignment."""

    student_name = serializers.CharField(
        source='student.user.get_full_name',
        read_only=True
    )
    enrollment_number = serializers.CharField(
        source='student.enrollment_number',
        read_only=True
    )
    max_marks = serializers.IntegerField(
        source='assignment.max_marks',
        read_only=True
    )
    is_late = serializers.SerializerMethodField()

    class Meta:
        model = AssignmentSubmission
        fields = [
            'id', 'student', 'student_name', 'enrollment_number',
            'submitted_at', 'status', 'marks_obtained', 'max_marks', 'is_late'
        ]
        read_only_fields = fields

    def get_is_late(self, obj):
        return obj.status == 'late'


class SubmissionEvaluationSerializer(serializers.ModelSerializer):
    """Serializer for faculty grading submissions."""

    class Meta:
        model = AssignmentSubmission
        fields = ['id', 'marks_obtained', 'feedback', 'feedback_visible']

    def validate_marks_obtained(self, value):
        """Ensure marks don't exceed max_marks."""
        if value is not None:
            # Convert string to int/float if needed
            try:
                value = int(value) if isinstance(value, str) else value
            except (ValueError, TypeError):
                raise serializers.ValidationError('Marks must be a number.')
            
            max_marks = self.instance.assignment.max_marks
            if value > max_marks:
                raise serializers.ValidationError(
                    f'Marks cannot exceed {max_marks}.'
                )
            if value < 0:
                raise serializers.ValidationError(
                    'Marks cannot be negative.'
                )
        return value

    def update(self, instance, validated_data):
        """Update submission with evaluation data."""
        marks = validated_data.get('marks_obtained', instance.marks_obtained)
        
        # Convert string to int if needed
        if isinstance(marks, str):
            try:
                marks = int(marks)
            except (ValueError, TypeError):
                marks = instance.marks_obtained
        
        instance.marks_obtained = marks
        instance.feedback = validated_data.get('feedback', instance.feedback)
        instance.feedback_visible = validated_data.get('feedback_visible', instance.feedback_visible)
        
        # Auto-set status to evaluated if marks are assigned
        if instance.marks_obtained is not None:
            instance.status = 'evaluated'
        
        instance.save()
        return instance
