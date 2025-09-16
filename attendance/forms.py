from django import forms
from .models import Student

class StudentForm(forms.ModelForm):
    # make the photo field optional so either upload OR webcam capture is accepted
    photo = forms.ImageField(required=False)

    class Meta:
        model = Student
        fields = ["name", "roll", "photo"]

class ImageUploadForm(forms.Form):
    image = forms.ImageField()
