from rest_framework import serializers
from .models import Branch, Company

class CompanySerializer(serializers.ModelSerializer):
    class Meta:
        model = Company
        fields = ("id", "name")
        read_only_fields = fields

class BranchSerializer(serializers.ModelSerializer):
    company = CompanySerializer(read_only=True)

    class Meta:
        model = Branch
        fields = ("id", "name", "company")
        read_only_fields = fields
