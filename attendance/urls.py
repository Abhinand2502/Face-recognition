from django.urls import path
from . import views

app_name = "attendance"

urlpatterns = [
    path("", views.home, name="home"),
    path("enroll/", views.enroll_student, name="enroll"),
    path("students/", views.students_list, name="students"),
    path("webcam/", views.webcam_page, name="webcam"),
    path("api/webcam_mark/", views.webcam_mark_ajax, name="webcam_mark_ajax"),
    path("attendance-list/", views.attendance_list, name="attendance_list"),
    path("students/<int:pk>/edit/", views.edit_student, name="edit_student"),
    path("students/<int:pk>/delete/", views.delete_student, name="delete_student"),
     path("attendance/all/", views.all_attendance, name="all_attendance"),
]
