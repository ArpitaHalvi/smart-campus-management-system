from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.validators import UniqueValidator
from accounts.models import User
from academics.models import Department
from .models import Faculty


class UserDetailSerializer(serializers.ModelSerializer):
    """Read-only nested user details for Faculty."""
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'email']
        read_only_fields = ['id', 'first_name', 'last_name', 'email']


class DepartmentDetailSerializer(serializers.ModelSerializer):
    """Read-only nested department details for Faculty."""
    class Meta:
        model = Department
        fields = ['id', 'name', 'code']
        read_only_fields = ['id', 'name', 'code']


def next_employee_id():
    """
    The next free faculty ID, F001, F002 ... It continues from the highest
    number already used in that style, so hand-typed IDs (such as "101") never
    clash with it. A preview, not a reservation; the unique constraint is the
    final guard (see FacultySerializer.create).
    """
    highest = 0
    for value in Faculty.objects.filter(employee_id__regex=r'^F[0-9]+$').values_list('employee_id', flat=True):
        highest = max(highest, int(value[1:]))
    return f'F{highest + 1:03d}'


DEACTIVATION_NOTE = 'Faculty record deactivated'


class FacultySerializer(serializers.ModelSerializer):

    user = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            role=User.Role.FACULTY,
            status=User.Status.ACTIVE
        ),
        # Declaring the field by hand drops the model's one-to-one check, so
        # without this a second record for the same account was a 500 error.
        validators=[UniqueValidator(
            queryset=Faculty.objects.all(),
            message='This account already has a faculty record.'
        )]
    )
    
    # Optional: left blank, the next free ID (F001, F002 ...) is assigned
    employee_id = serializers.CharField(max_length=20, required=False, allow_blank=True)
    user_details = UserDetailSerializer(source='user', read_only=True)
    department_details = DepartmentDetailSerializer(source='department', read_only=True)

    class Meta:
        model = Faculty
        fields = [
            'id',
            'user',
            'user_details',
            'employee_id',
            'department',
            'department_details',
            'designation',
            'qualification',
            'specialization',
            'phone',
            'joining_date',
            'is_active',
            'created_at',
            'updated_at'
        ]

        read_only_fields = ['id', 'user_details', 'department_details', 'created_at', 'updated_at']

    def validate_employee_id(self, value):
        value = value.strip().upper()
        if not value:
            if self.instance is not None:
                raise serializers.ValidationError('Enter an employee ID.')
            return value  # blank on create: one is generated
        taken = Faculty.objects.filter(employee_id__iexact=value)
        if self.instance is not None:
            taken = taken.exclude(pk=self.instance.pk)
        if taken.exists():
            raise serializers.ValidationError('That employee ID is already in use.')
        return value

    def create(self, validated_data):
        if validated_data.get('employee_id'):
            return super().create(validated_data)
        # Auto-generated ID: if two admins race for the same number the unique
        # constraint rejects one, which simply takes the next number.
        for _ in range(5):
            validated_data['employee_id'] = next_employee_id()
            try:
                with transaction.atomic():
                    return super().create(validated_data)
            except IntegrityError:
                continue
        raise serializers.ValidationError(
            {'employee_id': 'Could not generate an employee ID. Please try again.'}
        )

    @transaction.atomic
    def update(self, instance, validated_data):
        was_active = instance.is_active
        faculty = super().update(instance, validated_data)
        user = faculty.user
        # Deactivating a faculty record also switches off the login, like archiving a
        # student does; reactivating restores it, but only if this is what turned it off
        # (an admin's separate suspension is left alone).
        if was_active and not faculty.is_active and user.status == User.Status.ACTIVE:
            user.status = User.Status.INACTIVE
            user.status_reason = DEACTIVATION_NOTE
            user.save()
        elif not was_active and faculty.is_active and (
            user.status == User.Status.INACTIVE and user.status_reason == DEACTIVATION_NOTE
        ):
            user.status = User.Status.ACTIVE
            user.status_reason = ''
            user.save()
        return faculty
