# attendance/views.py
from django.shortcuts import render, redirect
from django.urls import reverse
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt

from .forms import StudentForm, ImageUploadForm
from .models import Student, Attendance

from PIL import Image
import io, base64, json, numpy as np
from django.core.files.base import ContentFile
import uuid
import base64
import io
from PIL import Image
import numpy as np

from django.shortcuts import render
from .models import Student, Attendance

from django.utils.timezone import now
from django.db.models import Count

def home(request):
    today = now().date()

    total_students = Student.objects.count()

    # Count unique students who have an attendance record today
    todays_present = (
        Attendance.objects.filter(timestamp__date=today)
        .values("student")
        .distinct()
        .count()
    )

    pending_enroll = Student.objects.filter(photo__isnull=True).count()

    recent_attendance = Attendance.objects.select_related("student").order_by("-timestamp")[:5]

    return render(request, "attendance/home.html", {
        "total_students": total_students,
        "todays_present": todays_present,
        "pending_enroll": pending_enroll,
        "recent_attendance": recent_attendance,
    })


# at top of the file (add these imports)
from django.core.files.base import ContentFile
import uuid


def enroll_student(request):
    # lazy import face util functions
    try:
        from .face_utils import image_file_to_array, get_face_encodings_from_array
    except Exception:
        image_file_to_array = None
        get_face_encodings_from_array = None

    if request.method == "POST":
        form = StudentForm(request.POST, request.FILES)
        # prefer webcam data if present
        webcam_b64 = request.POST.get("webcam_image", "").strip()

        if form.is_valid():
            if get_face_encodings_from_array is None:
                messages.error(request, "Face recognition library is not installed. Enrollment is disabled until it's installed.")
                return redirect(reverse("attendance:home"))

            student = form.save(commit=False)

            # Decide source of image:
            img_file = None
            try:
                if webcam_b64:
                    # Expect format like "data:image/png;base64,...."
                    try:
                        header, data = webcam_b64.split(",", 1)
                    except ValueError:
                        raise ValueError("Invalid webcam image data")

                    img_bytes = base64.b64decode(data)
                    # Create a filename and save into the ImageField later
                    filename = f"webcam_{uuid.uuid4().hex[:8]}.jpg"

                    # convert to numpy array for encoding function (use PIL)
                    pil = Image.open(io.BytesIO(img_bytes)).convert("RGB")
                    arr = np.array(pil)

                    # run face encodings on numpy array
                    encs = get_face_encodings_from_array(arr)
                    if not encs:
                        messages.error(request, "No face detected in webcam capture. Try again with a clearer image.")
                        return render(request, "attendance/enroll.html", {"form": form})

                    encoding = encs[0].tolist() if hasattr(encs[0], "tolist") else encs[0]
                    student.set_encoding(encoding)

                    # save the captured image into the ImageField
                    student.photo.save(filename, ContentFile(img_bytes), save=False)
                    student.save()
                    messages.success(request, "Student enrolled (webcam).")
                    return redirect(reverse("attendance:students"))

                else:
                    # Use uploaded file from form (keeps existing behavior)
                    uploaded = request.FILES.get("photo")
                    if not uploaded:
                        messages.error(request, "Please upload a photo or use the webcam.")
                        return render(request, "attendance/enroll.html", {"form": form})

                    # If image_file_to_array accepts file-like, reuse it. Otherwise open with PIL
                    try:
                        arr = image_file_to_array(uploaded)
                    except Exception:
                        # fallback: open with PIL then to numpy
                        uploaded.seek(0)
                        pil = Image.open(uploaded).convert("RGB")
                        arr = np.array(pil)

                    encs = get_face_encodings_from_array(arr)
                    if not encs:
                        messages.error(request, "No face detected. Upload a clear frontal photo.")
                        return render(request, "attendance/enroll.html", {"form": form})

                    encoding = encs[0].tolist() if hasattr(encs[0], "tolist") else encs[0]
                    student.set_encoding(encoding)
                    student.save()
                    messages.success(request, "Student enrolled (upload).")
                    return redirect(reverse("attendance:students"))

            except Exception as e:
                # keep error message descriptive but not too verbose
                messages.error(request, f"Image processing error: {e}")
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = StudentForm()

    return render(request, "attendance/enroll.html", {"form": form})



from django.shortcuts import render, get_object_or_404, redirect
from django.core.paginator import Paginator
from django.db.models import Q

def students_list(request):
    """
    Students list with search and pagination.
    Supports search by:
      - q (partial search on name or roll)
      - key (exact roll or partial match fallback)
    Example URLs:
      /students/?q=John
      /students/?key=CS101
      /students/?q=an&page=2
    """
    q = (request.GET.get('q') or '').strip()
    key = (request.GET.get('key') or '').strip()

    qs = Student.objects.all().order_by('roll')  # stable ordering by roll

    if key:
        # Prefer exact match on roll, else partial match on name or roll
        qs_exact = qs.filter(roll__iexact=key)
        if qs_exact.exists():
            qs = qs_exact
        else:
            qs = qs.filter(Q(name__icontains=key) | Q(roll__icontains=key))
    elif q:
        qs = qs.filter(Q(name__icontains=q) | Q(roll__icontains=q))

    # Pagination
    per_page = 12
    paginator = Paginator(qs, per_page)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, "attendance/students.html", {
        "students": page_obj,   # iterate this in template
        "page_obj": page_obj,   # for pagination controls
    })


def attendance_list(request):
    records = Attendance.objects.select_related("student").order_by("-timestamp")[:200]
    return render(request, "attendance/attendance_list.html", {"records": records})





def webcam_page(request):
    # a page with webcam preview and Capture button that POSTs base64 to webcam_mark_ajax
    return render(request, "attendance/webcam.html")


@csrf_exempt
def webcam_mark_ajax(request):
    # lazy import face util functions
    try:
        from .face_utils import get_face_encodings_from_array, compare_encodings
    except Exception:
        get_face_encodings_from_array = None
        compare_encodings = None

    if request.method != "POST":
        return JsonResponse({"ok": False, "error": "POST required"}, status=400)

    if get_face_encodings_from_array is None:
        return JsonResponse({"ok": False, "error": "face_recognition not installed"}, status=400)

    try:
        payload = json.loads(request.body.decode("utf-8"))
    except Exception:
        return JsonResponse({"ok": False, "error": "invalid JSON"}, status=400)

    img_b64 = payload.get("image")
    if not img_b64:
        return JsonResponse({"ok": False, "error": "no image provided"}, status=400)

    try:
        header, data = img_b64.split(",", 1)
    except Exception:
        return JsonResponse({"ok": False, "error": "invalid image data"}, status=400)

    try:
        img_bytes = base64.b64decode(data)
    except Exception:
        return JsonResponse({"ok": False, "error": "invalid base64"}, status=400)

    try:
        pil = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    except Exception:
        return JsonResponse({"ok": False, "error": "cannot open image"}, status=400)

    arr = np.array(pil)
    try:
        encs = get_face_encodings_from_array(arr)
    except ImportError:
        return JsonResponse({"ok": False, "error": "face_recognition not installed"}, status=400)
    except Exception as e:
        return JsonResponse({"ok": False, "error": f"error encoding faces: {e}"}, status=400)

    if not encs:
        return JsonResponse({"ok": True, "matches": [], "message": "No faces detected"})

    students = Student.objects.exclude(encoding_json__isnull=True).exclude(encoding_json__exact="")
    known = [(s, s.get_encoding()) for s in students if s.get_encoding()]
    threshold = 0.55
    matches = []
    for face_enc in encs:
        best_student = None
        best_dist = 1e9
        for s, known_enc in known:
            d = compare_encodings(known_enc, face_enc)
            if d < best_dist:
                best_dist = d
                best_student = s
        if best_student and best_dist <= threshold:
            # create Attendance (optionally attach photo)
            Attendance.objects.create(student=best_student)
            matches.append({"roll": best_student.roll, "name": best_student.name, "distance": best_dist})

    return JsonResponse({"ok": True, "matches": matches})

from django.shortcuts import get_object_or_404
from django.core.files.storage import default_storage
import os

def edit_student(request, pk):
    student = get_object_or_404(Student, pk=pk)

    if request.method == "POST":
        form = StudentForm(request.POST, request.FILES, instance=student)
        if form.is_valid():
            # if new photo uploaded, delete old file first to avoid orphan files
            if "photo" in request.FILES and student.photo:
                try:
                    student.photo.delete(save=False)
                except Exception:
                    pass
            form.save()
            messages.success(request, "Student updated.")
            return redirect(reverse("attendance:students"))
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = StudentForm(instance=student)

    return render(request, "attendance/enroll.html", {"form": form, "editing": True, "student": student})


def delete_student(request, pk):
    student = get_object_or_404(Student, pk=pk)

    if request.method == "POST":
        # remove photo file from storage if present
        if student.photo:
            try:
                student.photo.delete(save=False)
            except Exception:
                pass
        student.delete()
        messages.success(request, "Student deleted.")
        return redirect(reverse("attendance:students"))

    # GET — show confirmation page
    return render(request, "attendance/confirm_delete_student.html", {"student": student})




from django.shortcuts import render
from .models import Student, Attendance
from django.db.models import Prefetch

def all_attendance(request):
    """
    Build a matrix of attendance where columns are distinct dates and rows are students.
    """
    # students ordered by roll (numeric rolls will sort lexicographically unless stored as int)
    # if roll is numeric string and you want numeric sort, convert with Key (but keep simple here)
    students = Student.objects.order_by('roll')

    # get distinct dates that have attendance records (as date objects), oldest-first
    dates = list(Attendance.objects.dates('timestamp', 'day', order='ASC'))

    # fetch all attendance rows (student_id, date) in one query
    att_qs = Attendance.objects.select_related('student').only('student_id', 'timestamp')
    present_set = set((a.student_id, a.timestamp.date()) for a in att_qs)

    total_dates = len(dates)

    # Build rows for template
    rows = []
    for s in students:
        present_count = 0
        marks = []
        for d in dates:
            present = (s.id, d) in present_set
            marks.append(present)
            if present:
                present_count += 1
        percent = (present_count / total_dates * 100) if total_dates > 0 else None
        rows.append({
            "student": s,
            "marks": marks,           # list of booleans aligned with `dates`
            "present_count": present_count,
            "percentage": percent,
        })

    context = {
        "dates": dates,
        "rows": rows,
        "total_dates": total_dates,
    }
    return render(request, "attendance/all_attendance.html", context)



