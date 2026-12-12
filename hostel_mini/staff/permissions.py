from rest_framework.permissions import BasePermission


def is_admin_user(user):
    if not user or not user.is_authenticated or not user.is_active:
        return False
    if user.is_superuser or user.is_staff:
        return True
    try:
        return bool(user.employee_profile.role and user.employee_profile.role.code == "admin")
    except Exception:
        return False


def is_receptionist_user(user):
    if not user or not user.is_authenticated or not user.is_active:
        return False
    try:
        employee = user.employee_profile
        return bool(employee.is_active and employee.role and employee.role.code == "receptionist")
    except Exception:
        return False


def get_branch_manager_branch_id(user):
    if not user or not user.is_authenticated or not user.is_active:
        return None
    try:
        employee = user.employee_profile
        if employee.is_active and employee.role and employee.role.code == "manager":
            return employee.home_branch_id
    except Exception:
        pass
    return None


def is_branch_manager_user(user):
    return get_branch_manager_branch_id(user) is not None


class IsAdmin(BasePermission):
    def has_permission(self, request, view):
        return request.method == "OPTIONS" or is_admin_user(request.user)


class IsAdminOrReceptionistReadOnly(BasePermission):
    """Admins can manage the resource; receptionists can only view it."""

    def has_permission(self, request, view):
        if request.method == "OPTIONS":
            return True
        if is_admin_user(request.user):
            return True
        return bool(
            request.method in ("GET", "HEAD", "OPTIONS")
            and (is_receptionist_user(request.user) or is_branch_manager_user(request.user))
        )


class IsAdminWritePublicReadOnly(BasePermission):
    """Keep public catalog reads while restricting all catalog writes to admins."""

    def has_permission(self, request, view):
        return request.method in ("GET", "HEAD", "OPTIONS") or is_admin_user(request.user)


class IsAdminOrReceptionist(BasePermission):
    """Allow staff operations for admins and receptionists."""

    def has_permission(self, request, view):
        return (
            request.method == "OPTIONS"
            or is_admin_user(request.user)
            or is_receptionist_user(request.user)
            or is_branch_manager_user(request.user)
        )


class IsAdminOrBranchManager(BasePermission):
    """Branch manager writes must be further constrained to their assigned branch."""

    def has_permission(self, request, view):
        return request.method == "OPTIONS" or is_admin_user(request.user) or is_branch_manager_user(request.user)


class IsAdminOrBranchManagerWritePublicReadOnly(BasePermission):
    """Catalogs stay publicly readable; admins and scoped managers can write."""

    def has_permission(self, request, view):
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        return is_admin_user(request.user) or is_branch_manager_user(request.user)


class IsAdminOrBranchManagerOrReceptionist(BasePermission):
    def has_permission(self, request, view):
        return (
            request.method == "OPTIONS"
            or is_admin_user(request.user)
            or is_branch_manager_user(request.user)
            or is_receptionist_user(request.user)
        )


class IsBookingCreator(BasePermission):
    """Customers may book online; receptionists and admins may create walk-ins."""

    def has_permission(self, request, view):
        user = request.user
        if request.method == "OPTIONS":
            return True
        if is_admin_user(user):
            return True
        # The public booking form accepts customer details directly and requires
        # an online deposit before the booking is confirmed. Allow that guest
        # checkout without an account; staff walk-in creation remains protected.
        if request.method == "POST" and request.data.get("online_payment") is True:
            return True
        if not user or not user.is_authenticated or not user.is_active:
            return False
        if is_receptionist_user(user):
            return True
        if is_branch_manager_user(user):
            return True
        try:
            employee = user.employee_profile
            return bool(employee.is_active and employee.role and employee.role.code == "user")
        except Exception:
            return True


class IsEmployee(BasePermission):
    """Allow writes only for users linked to a staff employee profile."""

    def has_permission(self, request, view):
        user = request.user
        return is_admin_user(user) or is_receptionist_user(user)
