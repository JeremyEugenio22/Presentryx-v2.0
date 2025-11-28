"""
Face Recognition Module for Presentryx Attendance System
Compares captured faces with stored student biometric data.
Uses face_recognition and OpenCV for accurate face matching.
"""

import face_recognition
import numpy as np
import base64
import io
from PIL import Image
import json
import logging
from typing import Dict, List, Tuple, Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FaceRecognitionEngine:
    """
    Handles face encoding, comparison, and student matching.
    """
    
    def __init__(self, tolerance: float = 0.6, model: str = "hog"):
        """
        Initialize the face recognition engine.
        
        Args:
            tolerance: Distance threshold for face matching (0.0-1.0).
                      Lower = stricter matching. Default 0.6 works well.
            model: "hog" (faster, CPU) or "cnn" (slower, GPU, more accurate)
        """
        self.tolerance = tolerance
        self.model = model
        self.known_face_encodings: Dict[str, List] = {}  # {student_id: [encoding]}
        self.known_face_names: Dict[str, str] = {}  # {encoding_index: student_name}
        
    def image_to_encoding(self, image_source) -> Optional[np.ndarray]:
        """
        Convert an image (base64, filepath, or PIL Image) to face encoding.
        
        Args:
            image_source: Base64 string, file path, or PIL Image object
            
        Returns:
            Face encoding (512-d numpy array) or None if no face detected
        """
        try:
            # Convert to PIL Image if needed
            if isinstance(image_source, str):
                if image_source.startswith("data:image"):
                    # Base64 encoded image (from canvas capture)
                    image = self._base64_to_pil(image_source)
                else:
                    # File path
                    image = Image.open(image_source)
            else:
                image = image_source
            
            # Convert to RGB (face_recognition requires RGB)
            if image.mode != "RGB":
                image = image.convert("RGB")
            
            # Convert PIL to numpy array
            image_array = np.array(image)
            
            # Find faces in the image
            face_locations = face_recognition.face_locations(image_array, model=self.model)
            
            if not face_locations:
                logger.warning("No face detected in the provided image.")
                return None
            
            # Encode the first (largest) face found
            face_encodings = face_recognition.face_encodings(image_array, face_locations)
            
            if not face_encodings:
                logger.warning("Could not encode the detected face.")
                return None
            
            return face_encodings[0]  # Return the first face encoding
            
        except Exception as e:
            logger.error(f"Error converting image to encoding: {str(e)}")
            return None
    
    def _base64_to_pil(self, base64_string: str) -> Image.Image:
        """
        Convert base64 image string to PIL Image.
        Handles data URIs (e.g., from canvas.toDataURL()).
        """
        # Remove data URI prefix if present
        if "," in base64_string:
            base64_string = base64_string.split(",")[1]
        
        # Decode base64
        image_data = base64.b64decode(base64_string)
        
        # Open as PIL Image
        image = Image.open(io.BytesIO(image_data))
        return image
    
    def add_known_face(self, student_id: str, student_name: str, image_source) -> bool:
        """
        Register a known student face (from signup/enrollment).
        
        Args:
            student_id: Unique student identifier
            student_name: Student's full name
            image_source: Base64, filepath, or PIL Image
            
        Returns:
            True if face was successfully added, False otherwise
        """
        encoding = self.image_to_encoding(image_source)
        
        if encoding is None:
            logger.warning(f"Could not add face for student {student_name} ({student_id})")
            return False
        
        if student_id not in self.known_face_encodings:
            self.known_face_encodings[student_id] = []
        
        self.known_face_encodings[student_id].append({
            "encoding": encoding,
            "name": student_name
        })
        
        logger.info(f"Added face for student: {student_name} ({student_id})")
        return True
    
    def match_face(self, captured_image) -> Dict[str, any]:
        """
        Match a captured face against known student faces.
        
        Args:
            captured_image: Base64, filepath, or PIL Image from attendance scan
            
        Returns:
            {
                "matched": bool,
                "student_id": str or None,
                "student_name": str or None,
                "confidence": float (0-1, higher = better match),
                "message": str
            }
        """
        captured_encoding = self.image_to_encoding(captured_image)
        
        if captured_encoding is None:
            return {
                "matched": False,
                "student_id": None,
                "student_name": None,
                "confidence": 0.0,
                "message": "❌ No face detected in the captured image. Please try again."
            }
        
        # Flatten all known encodings for comparison
        all_encodings = []
        all_student_data = []
        
        for student_id, face_data_list in self.known_face_encodings.items():
            for face_data in face_data_list:
                all_encodings.append(face_data["encoding"])
                all_student_data.append({
                    "student_id": student_id,
                    "student_name": face_data["name"]
                })
        
        if not all_encodings:
            return {
                "matched": False,
                "student_id": None,
                "student_name": None,
                "confidence": 0.0,
                "message": "❌ No registered student faces in the system."
            }
        
        # Compare faces using face_recognition library
        face_distances = face_recognition.compare_faces(
            all_encodings, 
            captured_encoding, 
            tolerance=self.tolerance
        )
        
        # Get distance scores (lower = better match)
        distance_scores = face_recognition.face_distance(
            all_encodings,
            captured_encoding
        )
        
        # Find the best match
        best_match_index = np.argmin(distance_scores)
        best_distance = distance_scores[best_match_index]
        
        # Check if it's a good match (below tolerance)
        if face_distances[best_match_index]:
            # Convert distance to confidence (inverse relationship)
            confidence = 1.0 - best_distance
            
            student_info = all_student_data[best_match_index]
            
            return {
                "matched": True,
                "student_id": student_info["student_id"],
                "student_name": student_info["student_name"],
                "confidence": round(confidence, 3),
                "message": f"✅ Face matched! Student: {student_info['student_name']} (Confidence: {confidence:.1%})"
            }
        else:
            # No good match found
            confidence = 1.0 - best_distance
            
            return {
                "matched": False,
                "student_id": None,
                "student_name": None,
                "confidence": round(confidence, 3),
                "message": f"❌ No matching student found. Best match was {confidence:.1%} confident. Please scan a registered student."
            }
    
    def batch_load_student_faces(self, students_data: List[Dict]) -> Dict[str, int]:
        """
        Load multiple student faces at once (e.g., from database query).
        
        Args:
            students_data: List of dicts with keys:
                - student_id: str
                - firstname: str
                - lastname: str
                - photo_data: str (base64 image)
                
        Returns:
            {
                "loaded": int (successful loads),
                "failed": int (failed loads),
                "total": int
            }
        """
        loaded = 0
        failed = 0
        
        for student in students_data:
            try:
                student_id = str(student.get("student_id", ""))
                firstname = student.get("firstname", "")
                lastname = student.get("lastname", "")
                photo_data = student.get("photo_data", "")
                
                if not student_id or not photo_data:
                    failed += 1
                    continue
                
                full_name = f"{firstname} {lastname}".strip()
                
                if self.add_known_face(student_id, full_name, photo_data):
                    loaded += 1
                else:
                    failed += 1
                    
            except Exception as e:
                logger.error(f"Error loading face for student: {str(e)}")
                failed += 1
        
        return {
            "loaded": loaded,
            "failed": failed,
            "total": len(students_data)
        }
    
    def get_stats(self) -> Dict:
        """
        Get statistics about loaded faces.
        """
        total_students = len(self.known_face_encodings)
        total_faces = sum(len(faces) for faces in self.known_face_encodings.values())
        
        return {
            "total_students": total_students,
            "total_face_encodings": total_faces,
            "tolerance": self.tolerance,
            "model": self.model
        }


# --- Utility Functions ---

def verify_student_photo(photo_base64: str) -> Dict[str, any]:
    """
    Verify that a photo contains a valid face for enrollment.
    Called during signup to ensure photo quality.
    """
    engine = FaceRecognitionEngine()
    encoding = engine.image_to_encoding(photo_base64)
    
    if encoding is not None:
        return {
            "valid": True,
            "message": "✅ Photo contains a clear face. Ready for enrollment."
        }
    else:
        return {
            "valid": False,
            "message": "❌ No face detected. Please upload a clearer photo."
        }


def serialize_encodings(encodings_dict: Dict) -> str:
    """
    Convert encodings dict to JSON (for storage).
    Note: numpy arrays need conversion.
    """
    serializable = {}
    for student_id, face_list in encodings_dict.items():
        serializable[student_id] = [
            {
                "encoding": face["encoding"].tolist(),  # Convert numpy array to list
                "name": face["name"]
            }
            for face in face_list
        ]
    return json.dumps(serializable)


def deserialize_encodings(encodings_json: str) -> Dict:
    """
    Convert JSON back to encodings dict.
    """
    data = json.loads(encodings_json)
    deserialized = {}
    for student_id, face_list in data.items():
        deserialized[student_id] = [
            {
                "encoding": np.array(face["encoding"]),  # Convert list back to numpy array
                "name": face["name"]
            }
            for face in face_list
        ]
    return deserialized


# --- Initialize Global Engine ---
face_engine = FaceRecognitionEngine(tolerance=0.6, model="hog")

if __name__ == "__main__":
    # Test usage
    print("✅ Face Recognition Module Loaded Successfully")
    print(f"Current Configuration: {face_engine.get_stats()}")
