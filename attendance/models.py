from django.db import models
import json

class Student(models.Model):
    name = models.CharField(max_length=120)
    roll = models.CharField(max_length=50, unique=True)
    photo = models.ImageField(upload_to="students/")
    encoding_json = models.TextField(blank=True, null=True)  # save list of floats as JSON

    def set_encoding(self, encoding):
        self.encoding_json = json.dumps(encoding)

    def get_encoding(self):
        if not self.encoding_json:
            return None
        return json.loads(self.encoding_json)

    def __str__(self):
        return f"{self.roll} - {self.name}"

class Attendance(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendances")
    timestamp = models.DateTimeField(auto_now_add=True)
    photo = models.ImageField(upload_to="attendance_photos/", null=True, blank=True)

    def __str__(self):
        return f"{self.student} @ {self.timestamp:%Y-%m-%d %H:%M:%S}"
