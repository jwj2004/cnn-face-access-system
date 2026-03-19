from django.contrib import admin

from .models import FaceSample, RecognitionRecord


@admin.register(FaceSample)
class FaceSampleAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "created_at")
    list_filter = ("created_at",)
    search_fields = ("user__username",)


@admin.register(RecognitionRecord)
class RecognitionRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "recognized", "confidence", "created_at")
    list_filter = ("recognized", "created_at")
    search_fields = ("user__username",)

