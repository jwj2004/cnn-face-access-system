from django.conf import settings
from django.db import models
from django.utils import timezone

# 注意：这里只保留模型定义，不导入任何 serializers/views 相关内容
class FaceSample(models.Model):
    """
    保存用户的人脸采集图片及可选的特征向量（嵌入向量）。
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="face_samples"
    )
    image = models.ImageField(upload_to="faces/%Y/%m/%d/")  # 优化：按日期分目录存储
    embedding = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)  # 替换auto_now_add，支持手动指定时间

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "人脸样本"
        verbose_name_plural = "人脸样本"
        indexes = [
            models.Index(fields=["user", "created_at"]),  # 新增索引：优化用户样本查询
        ]

    def __str__(self) -> str:
        return f"FaceSample(user={self.user.username}, id={self.id})"  # 优化：显示用户名而非ID


class RecognitionRecord(models.Model):
    """
    一次人脸识别的记录，用于管理员查看近七天的识别情况。
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recognition_records",
    )
    image = models.ImageField(upload_to="recognitions/%Y/%m/%d/", null=True, blank=True)  # 优化：按日期分目录
    recognized = models.BooleanField(default=False)
    confidence = models.FloatField(null=True, blank=True, help_text="人脸识别相似度（0-1）")
    created_at = models.DateTimeField(default=timezone.now)  # 替换auto_now_add，支持手动指定
    remark = models.CharField(max_length=255, blank=True, help_text="识别备注（如失败原因）")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "识别记录"
        verbose_name_plural = "识别记录"
        indexes = [
            models.Index(fields=["user", "created_at"]),  # 新增索引：优化用户记录查询
            models.Index(fields=["recognized", "created_at"]),  # 新增索引：优化状态筛选
        ]

    def __str__(self) -> str:
        username = self.user.username if self.user else "未知"
        return f"RecognitionRecord(id={self.id}, user={username}, recognized={self.recognized})"  # 优化：显示用户名

    def save(self, *args, **kwargs):
        """扩展：自动补充remark（如果未识别且无备注）"""
        if not self.recognized and not self.remark:
            self.remark = "未匹配到有效用户"
        super().save(*args, **kwargs)