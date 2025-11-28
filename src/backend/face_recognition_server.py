#!/usr/bin/env python
"""
Face Recognition Server (Python)
Runs as a subprocess and listens for commands from Node.js
Handles all face recognition operations via JSON RPC
"""

import sys
import json
import logging
from face_recognition_module import (
    FaceRecognitionEngine,
    verify_student_photo
)

# Configure logging to stderr so it doesn't interfere with stdout communication
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger(__name__)

# Initialize the face recognition engine
face_engine = FaceRecognitionEngine(tolerance=0.6, model="hog")

def send_response(call_id, result):
    """Send a response back to Node.js"""
    response = {
        "id": call_id,
        "result": result
    }
    print(f"RESPONSE:{json.dumps(response)}", flush=True)

def handle_command(command):
    """
    Process a command from Node.js
    Command format: {
        "id": int,
        "function": str (function name),
        "args": dict (arguments)
    }
    """
    try:
        call_id = command.get("id")
        function_name = command.get("function")
        args = command.get("args", {})
        
        # Route to appropriate function
        if function_name == "verify_student_photo":
            result = verify_student_photo(args.get("photo_base64"))
            
        elif function_name == "batch_load_student_faces":
            students_data = args.get("students_data", [])
            result = face_engine.batch_load_student_faces(students_data)
            
        elif function_name == "match_face":
            captured_image = args.get("captured_image")
            result = face_engine.match_face(captured_image)
            
        elif function_name == "add_known_face":
            student_id = args.get("student_id")
            student_name = args.get("student_name")
            image_source = args.get("image_source")
            success = face_engine.add_known_face(student_id, student_name, image_source)
            result = success
            
        elif function_name == "get_stats":
            result = face_engine.get_stats()
            
        else:
            result = {"error": f"Unknown function: {function_name}"}
        
        send_response(call_id, result)
        
    except Exception as e:
        logger.error(f"Error handling command: {str(e)}", exc_info=True)
        send_response(command.get("id"), {
            "error": str(e),
            "message": "❌ Error processing face recognition request"
        })

def main():
    """Main loop - listen for commands from Node.js"""
    print("READY", flush=True)  # Signal to Node.js that we're ready
    logger.info("Face Recognition Server started and ready for commands")
    
    try:
        while True:
            # Read a line from stdin
            line = input()
            if line.strip():
                try:
                    command = json.loads(line)
                    handle_command(command)
                except json.JSONDecodeError as e:
                    logger.error(f"Invalid JSON received: {str(e)}")
                    
    except EOFError:
        logger.info("Face Recognition Server shutting down")
        sys.exit(0)
    except KeyboardInterrupt:
        logger.info("Face Recognition Server interrupted")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Unexpected error in main loop: {str(e)}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
