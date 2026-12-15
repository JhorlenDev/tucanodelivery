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

class TeamMemberSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    name = serializers.SerializerMethodField()

    def get_name(self, membership):
        return membership.user.get_full_name().strip() or membership.user.get_username()

    class Meta:
        model = Membership
        fields = ("id", "username", "name", "role", "active")
        read_only_fields = fields

class TeamMemberCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, trim_whitespace=True)
    username = serializers.CharField(max_length=150, validators=[UnicodeUsernameValidator()])
    password = serializers.CharField(write_only=True, min_length=10, max_length=128, trim_whitespace=False)
    role = serializers.ChoiceField(choices=[Membership.Role.ATTENDANT, Membership.Role.KITCHEN, Membership.Role.CASHIER, Membership.Role.COURIER, Membership.Role.MANAGER])

    def validate(self, attrs):
        user = get_user_model()(username=attrs["username"], first_name=attrs["name"])
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages})
        return attrs
