/**
 * Face Recognition API Bridge
 * Calls the Python face_recognition module via child_process
 * Provides endpoints for face enrollment and attendance matching
 */

const { spawn } = require("child_process");
const path = require("path");
const fs = require("fs");

// Store the Python process globally so it persists across requests
let pythonProcess = null;
let pythonReady = false;
let messageQueue = [];
let callbackMap = new Map();
let callId = 0;

/**
 * Initialize Python process for face recognition
 * Spawns a persistent Python subprocess that listens for commands
 */
function initializePythonProcess() {
  return new Promise((resolve, reject) => {
    if (pythonProcess && pythonReady) {
      resolve();
      return;
    }

    const pythonPath = path.join(__dirname, "face_recognition_server.py");

    pythonProcess = spawn("python", [pythonPath], {
      stdio: ["pipe", "pipe", "pipe"],
      cwd: __dirname,
    });

    let initComplete = false;

    pythonProcess.stdout.on("data", (data) => {
      const message = data.toString().trim();
      console.log("[Python STDOUT]:", message);

      if (message.includes("READY")) {
        pythonReady = true;
        initComplete = true;
        resolve();
      } else if (message.startsWith("RESPONSE:")) {
        // Parse response from Python
        try {
          const jsonStr = message.substring("RESPONSE:".length);
          const response = JSON.parse(jsonStr);
          const { id, result } = response;

          if (callbackMap.has(id)) {
            const callback = callbackMap.get(id);
            callbackMap.delete(id);
            callback(null, result);
          }
        } catch (err) {
          console.error("Error parsing Python response:", err);
        }
      }
    });

    pythonProcess.stderr.on("data", (data) => {
      const error = data.toString().trim();
      console.error("[Python STDERR]:", error);
    });

    pythonProcess.on("error", (err) => {
      console.error("Failed to start Python process:", err);
      pythonReady = false;
      if (!initComplete) {
        reject(err);
      }
    });

    pythonProcess.on("exit", (code) => {
      console.warn(`Python process exited with code ${code}`);
      pythonReady = false;
      pythonProcess = null;
    });

    // Timeout for Python initialization
    setTimeout(() => {
      if (!initComplete) {
        reject(new Error("Python process initialization timeout"));
      }
    }, 10000);
  });
}

/**
 * Send a command to the Python process
 */
function callPythonFunction(functionName, args) {
  return new Promise((resolve, reject) => {
    if (!pythonProcess || !pythonReady) {
      reject(new Error("Python process not ready"));
      return;
    }

    const id = ++callId;
    const command = JSON.stringify({
      id,
      function: functionName,
      args: args,
    });

    // Set timeout for response
    const timeout = setTimeout(() => {
      callbackMap.delete(id);
      reject(new Error(`Python function call timeout: ${functionName}`));
    }, 30000); // 30 second timeout

    callbackMap.set(id, (err, result) => {
      clearTimeout(timeout);
      if (err) {
        reject(err);
      } else {
        resolve(result);
      }
    });

    try {
      pythonProcess.stdin.write(command + "\n");
    } catch (err) {
      callbackMap.delete(id);
      reject(err);
    }
  });
}

/**
 * Load student faces from database
 * Called on server startup to pre-load all enrolled student photos
 */
async function loadStudentFaces(studentsData) {
  try {
    const result = await callPythonFunction("batch_load_student_faces", {
      students_data: studentsData,
    });
    console.log("✅ Student faces loaded:", result);
    return result;
  } catch (err) {
    console.error("❌ Error loading student faces:", err.message);
    return { loaded: 0, failed: 0, total: 0 };
  }
}

/**
 * Verify a student's signup photo
 * Checks if photo contains a clear face before saving
 */
async function verifyStudentPhoto(photoBase64) {
  try {
    const result = await callPythonFunction("verify_student_photo", {
      photo_base64: photoBase64,
    });
    return result;
  } catch (err) {
    console.error("Error verifying photo:", err.message);
    return {
      valid: false,
      message: "❌ Error verifying photo. Please try again.",
    };
  }
}

/**
 * Match a captured attendance scan against known student faces
 * Returns the matched student info if successful
 */
async function matchAttendanceFace(capturedImage) {
  try {
    const result = await callPythonFunction("match_face", {
      captured_image: capturedImage,
    });
    return result;
  } catch (err) {
    console.error("Error matching face:", err.message);
    return {
      matched: false,
      student_id: null,
      student_name: null,
      confidence: 0,
      message: "❌ Error processing face scan. Please try again.",
    };
  }
}

/**
 * Add a new student face to the recognition system
 * Called when a student enrolls or updates their photo
 */
async function addStudentFace(studentId, firstName, lastName, photoBase64) {
  try {
    const result = await callPythonFunction("add_known_face", {
      student_id: studentId.toString(),
      student_name: `${firstName} ${lastName}`,
      image_source: photoBase64,
    });
    return {
      success: result,
      message: result
        ? `✅ Face enrolled for ${firstName} ${lastName}`
        : `❌ Could not enroll face for ${firstName} ${lastName}`,
    };
  } catch (err) {
    console.error("Error adding student face:", err.message);
    return {
      success: false,
      message: "❌ Error enrolling face. Please try again.",
    };
  }
}

/**
 * Get statistics about the face recognition system
 */
async function getFaceStats() {
  try {
    const result = await callPythonFunction("get_stats", {});
    return result;
  } catch (err) {
    console.error("Error getting face stats:", err.message);
    return {
      total_students: 0,
      total_face_encodings: 0,
      error: "Could not retrieve stats",
    };
  }
}

module.exports = {
  initializePythonProcess,
  callPythonFunction,
  loadStudentFaces,
  verifyStudentPhoto,
  matchAttendanceFace,
  addStudentFace,
  getFaceStats,
};
