from rest_framework import viewsets, permissions
from .models import Customer
from .serializers import CustomerSerializer
from staff.permissions import IsAdminOrBranchManager, IsAdminOrReceptionistReadOnly, get_branch_manager_branch_id


class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all().order_by("-created_at")
    serializer_class = CustomerSerializer
    permission_classes = [IsAdminOrReceptionistReadOnly]
    filterset_fields = ["id_card_type", "nationality"]
    search_fields = ["full_name", "phone", "email", "id_card_number"]
    ordering_fields = ["full_name", "created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        branch_id = get_branch_manager_branch_id(self.request.user)
        if branch_id:
            return queryset.filter(bookings__branch_id=branch_id).distinct()
        return queryset

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAdminOrReceptionistReadOnly()]
        return [IsAdminOrBranchManager()]

    def perform_create(self, serializer):
        if get_branch_manager_branch_id(self.request.user):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Quản lý chi nhánh hãy tạo hồ sơ khách thông qua đơn walk-in tại chi nhánh.")
        serializer.save()
