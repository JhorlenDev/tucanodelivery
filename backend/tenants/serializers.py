from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from .models import Branch, Company, Membership

class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ("id", "name")
        read_only_fields = fields

class BranchSerializer(serializers.ModelSerializer):
    company = CompanySerializer(read_only=True)

    class Meta:
        model = Branch
        fields = ("id", "name", "company", "city")
        read_only_fields = fields

class BranchManagementSerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(source="company.name", max_length=180, required=False)

    class Meta:
        model = Branch
        fields = ("name", "city", "company_name")

    def validate_name(self, value):
        queryset = Branch.objects.filter(company=self.instance.company, name=value).exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("Já existe uma filial com este nome.")
        return value

    def update(self, instance, validated_data):
        company_data = validated_data.pop("company", None)
        instance = super().update(instance, validated_data)
        if company_data and "name" in company_data:
            instance.company.name = company_data["name"]
            instance.company.save(update_fields=["name"])
        return instance

def display_name(user):
    return user.get_full_name().strip() or user.get_username()

def check_password_strength(password, user):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"password": exc.messages})

class TeamMemberSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    name = serializers.SerializerMethodField()
    is_self = serializers.SerializerMethodField()
    can_edit_account = serializers.SerializerMethodField()
    can_manage_access = serializers.SerializerMethodField()

    def get_name(self, membership):
        return display_name(membership.user)

    def get_is_self(self, membership):
        return self.context["policy"].is_self(membership.user)

    def get_can_edit_account(self, membership):
        return self.context["policy"].manages_account(membership.user)

    def get_can_manage_access(self, membership):
        return self.context["policy"].manages_access(membership.user, membership.branch_id)

    class Meta:
        model = Membership
        fields = ("id", "username", "name", "role", "active", "is_self", "can_edit_account", "can_manage_access")
        read_only_fields = fields

ASSIGNABLE_ROLES = [Membership.Role.ATTENDANT, Membership.Role.KITCHEN, Membership.Role.CASHIER, Membership.Role.COURIER, Membership.Role.MANAGER]

class TeamMemberUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, trim_whitespace=True, required=False)
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLES, required=False)
    active = serializers.BooleanField(required=False)

class TeamPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, min_length=10, max_length=128, trim_whitespace=False)
    current_password = serializers.CharField(write_only=True, required=False, max_length=128, trim_whitespace=False)

    def validate(self, attrs):
        user = self.context["user"]
        # Quem troca a própria senha precisa provar que a conhece.
        if self.context["own"] and not user.check_password(attrs.get("current_password", "")):
            raise serializers.ValidationError({"current_password": "A senha atual não confere."})
        check_password_strength(attrs["password"], user)
        return attrs

class TeamMemberCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, trim_whitespace=True)
    username = serializers.CharField(max_length=150, validators=[UnicodeUsernameValidator()])
    password = serializers.CharField(write_only=True, min_length=10, max_length=128, trim_whitespace=False)
    role = serializers.ChoiceField(choices=ASSIGNABLE_ROLES)

    def validate(self, attrs):
        check_password_strength(attrs["password"], get_user_model()(username=attrs["username"], first_name=attrs["name"]))
        return attrs
