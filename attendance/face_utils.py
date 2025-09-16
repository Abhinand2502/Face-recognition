# attendance/face_utils.py
"""
Lightweight face utility wrappers that do a lazy check for the `face_recognition`
package. If face_recognition is not available, calling functions that require it
will raise ImportError with a helpful message.
"""

import numpy as np
from PIL import Image

# try to import face_recognition, but don't fail if it's missing
try:
    import face_recognition
except Exception:
    face_recognition = None

def image_file_to_array(file_obj):
    """Convert a Django UploadedFile or file-like object to an RGB numpy array."""
    pil = Image.open(file_obj)
    return np.array(pil.convert("RGB"))

def get_face_encodings_from_array(image_array):
    """Return list of 128-d face encodings (numpy arrays)."""
    if face_recognition is None:
        raise ImportError(
            "face_recognition is not installed. Install it to use face features."
        )
    return face_recognition.face_encodings(image_array)

def compare_encodings(known_encoding, candidate_encoding):
    """Euclidean distance between two encodings (float)."""
    return float(np.linalg.norm(np.array(known_encoding) - np.array(candidate_encoding)))
