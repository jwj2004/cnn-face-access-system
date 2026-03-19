from rest_framework.permissions import BasePermission


class IsAdminUser(BasePermission):
    """
    仅允许管理员用户访问的权限。
    """

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_staff)


class IsOwnerOrReadOnly(BasePermission):
    """
    对象级权限：允许对象所有者修改/删除，其他用户只读或拒绝。
    这里主要用于 FaceSample。
    """

    def has_object_permission(self, request, view, obj):
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        user = getattr(request, "user", None)
        return bool(user and obj.user_id == user.id)


