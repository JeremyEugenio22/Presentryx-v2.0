# Face Recognition Setup Guide

## Overview
This system uses **face_recognition** library to match captured attendance faces with student biometric data stored during signup.

## Installation

### 1. Install Python Dependencies

```bash
pip install face-recognition opencv-python Pillow numpy
```

**Requirements:**
- Python 3.7+
- face_recognition >= 1.3.0
- opencv-python >= 4.5.0
- Pillow >= 8.0.0
- numpy >= 1.19.0

### 2. Verify Installation

Test that face_recognition is working:
```bash
python -c "import face_recognition; print('✅ face_recognition imported successfully')"
```

### 3. Node.js Integration

The backend automatically tries to initialize the Python face recognition server on startup. If Python is not installed or face_recognition is missing, the system will log a warning but continue to work with fallback mode (no face matching).

## How It Works

### Student Signup Flow
1. Student uploads a facial biometric photo during signup
2. Photo is verified with `/api/verify-photo` endpoint
3. If valid (contains clear face), it's saved to the database
4. On login, the face encoding is added to the in-memory recognition engine

### Attendance Scanning Flow
1. Faculty activates camera in attendance scanner
2. Faculty captures a student's face
3. Captured face is sent to `/api/match-attendance-face` endpoint
4. System compares it against all enrolled student faces
5. If match found (with confidence threshold), student is automatically identified
6. Attendance is recorded with matched student info

### Face Matching Algorithm
- **Model:** HOG (Histogram of Oriented Gradients) - CPU-based, faster
  - Alternative: CNN (Convolutional Neural Network) - GPU, more accurate
- **Tolerance:** 0.6 (adjustable in `face_recognition_module.py`)
  - Lower = stricter matching (fewer false positives)
  - Higher = more lenient (more false positives)
- **Confidence:** Reported as 0-100% (1 - distance)

## API Endpoints

### POST `/api/verify-photo`
Verify that a signup photo contains a clear face.

**Request:**
```json
{
  "photo_data": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Response (Success):**
```json
{
  "valid": true,
  "message": "✅ Photo contains a clear face. Ready for enrollment."
}
```

**Response (No Face Detected):**
```json
{
  "valid": false,
  "message": "❌ No face detected. Please upload a clearer photo."
}
```

---

### POST `/api/match-attendance-face`
Match a captured attendance scan against enrolled student faces.

**Request:**
```json
{
  "captured_face": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
}
```

**Response (Match Found):**
```json
{
  "matched": true,
  "student_id": "2024-12345-SM-0",
  "student_name": "John Doe",
  "confidence": 0.95,
  "full_details": {
    "user_id": 5,
    "firstname": "John",
    "lastname": "Doe",
    "student_id": "2024-12345-SM-0"
  },
  "message": "✅ Face matched! Student: John Doe (Confidence: 95%)"
}
```

**Response (No Match):**
```json
{
  "matched": false,
  "student_id": null,
  "student_name": null,
  "confidence": 0.45,
  "message": "❌ No matching student found. Best match was 45% confident."
}
```

---

### GET `/api/face-stats`
Get statistics about the face recognition system.

**Response:**
```json
{
  "total_students": 45,
  "total_face_encodings": 45,
  "tolerance": 0.6,
  "model": "hog"
}
```

## Configuration

Edit `src/backend/face_recognition_module.py` to adjust:

```python
# Initialize engine with custom settings
face_engine = FaceRecognitionEngine(
    tolerance=0.6,      # Face matching threshold (0.0-1.0)
    model="hog"         # Use "hog" or "cnn"
)
```

**Tolerance Recommendations:**
- `0.5`: Very strict (recommended for high-security environments)
- `0.6`: Balanced (default, good for most cases)
- `0.7`: More lenient (may have more false positives)

## Troubleshooting

### Python Process Won't Start
```
⚠️ Face Recognition System initialization failed.
```

**Solution:**
1. Verify Python is installed: `python --version`
2. Install requirements: `pip install face-recognition opencv-python Pillow numpy`
3. Test import: `python -c "import face_recognition"`

### "No face detected" errors
- Photo quality is poor
- Face is too small or at extreme angle
- Photo is not actually a face image

**Solution:** Use well-lit, front-facing photos with clear facial features

### Slow attendance matching
The first scan after startup may be slower as the system loads student faces. Subsequent scans are faster.

**Solution:** Wait a few seconds after opening attendance scanner.

### False positives (wrong student matched)
Increase the tolerance threshold:

```python
face_engine = FaceRecognitionEngine(tolerance=0.55)  # Stricter
```

### False negatives (not matching real student)
Decrease the tolerance threshold:

```python
face_engine = FaceRecognitionEngine(tolerance=0.65)  # More lenient
```

## Performance Considerations

- **Memory:** ~50MB per 1000 enrolled students
- **First Load:** 2-5 seconds to load all student faces
- **Per-Scan:** 200-500ms to match against all enrolled students (HOG model)
  - CNN model: 1-2 seconds (slower but more accurate)
- **Recommended Max Students:** 500-1000 before switching to distributed system

## Privacy & Security

- Face encodings are 128-dimensional vectors, NOT reconstructible to original photos
- Encodings are stored only in memory during server runtime
- Original photos are stored in MySQL as base64 BLOB data
- All face matching happens server-side; client sends only captured image

## Future Enhancements

- [ ] Add GPU support via CUDA for faster CNN matching
- [ ] Implement face recognition confidence thresholds per student
- [ ] Add admin dashboard to manage enrolled faces
- [ ] Export/Import face encodings for multi-server setup
- [ ] Real-time face liveness detection (prevent spoofing with photos)
- [ ] Multiple face enrollments per student for accuracy

---

**Last Updated:** November 28, 2025
