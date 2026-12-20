# VEO — Final Master Project Specification
## AI-Powered Wearable Visual Assistant with Hands-Free Earbud Interaction

**Project name:** VEO  
**Project category:** Wearable AI, embedded systems, computer vision, OCR, natural language processing, and AI-powered accessibility  
**Project stage:** Hardware validation and MVP development  
**Primary objective:** Build a working prototype of smart glasses that capture text and visual information from the user's surroundings, process that information through AI, and communicate useful results directly through the user's wireless earbuds.

---

# 1. Project Vision

VEO is an AI-powered wearable visual assistant designed to help users understand the information in front of them without constantly needing to take out and operate a phone.

The system combines a small camera mounted on glasses, an ESP32 microcontroller, a companion phone, an AI backend, and wireless earbuds.

The glasses capture images of the user's surroundings. The images are transmitted to a backend that performs image processing, optical character recognition (OCR), and AI interpretation. The resulting information is returned to the companion phone, which delivers spoken responses through the user's connected earbuds.

The user should be able to ask VEO to read printed text, explain a document, summarize a page, translate information, identify relevant details in a captured image, or answer follow-up questions about what the camera has captured.

The long-term goal is to create a context-aware visual assistant that makes visual information accessible through natural conversation.

The initial version must prioritize a reliable end-to-end workflow over advanced features, miniaturization, or complex AI architecture.

**The defining user experience is simple: the user looks at something, asks VEO to read or explain it, and hears the result through their earbuds.**

# 2. Core Product Principles

Every implementation decision must follow these principles:

1. Build a real working product, not a visual mockup.
2. Verify hardware compatibility before implementing firmware.
3. Keep the firmware, backend, AI services, and companion application modular.
4. Keep computationally intensive AI processing off the ESP32.
5. Use the companion phone to manage earbuds, microphone access, and audio playback in the initial MVP.
6. Capture images only when requested or explicitly activated by the user.
7. Make spoken responses concise, understandable, and useful.
8. Support English and Arabic where the selected OCR, AI, and audio components permit.
9. Handle low-quality images and uncertain OCR results honestly.
10. Keep the initial implementation affordable and avoid unnecessary technologies.
11. Do not simulate features that have not been implemented.
12. Document all hardware limitations and unverified assumptions.

# 3. Selected Hardware

The following hardware has been selected for the initial prototype.

## 3.1 ESP32 development board

**Selected component:** The existing ESP32 development board owned by the project collaborator.

The expected board is an ESP32 DevKit V1, but the exact model must be confirmed before firmware implementation.

Expected capabilities include:

- Wi-Fi connectivity.
- GPIO pins for peripheral connections.
- Firmware execution.
- Communication with a backend over a wireless network.
- Basic camera-control and image-transfer operations.

The ESP32 will control the camera and transmit captured image data. It will not run large language models, advanced OCR engines, or computationally intensive vision-language models locally.

Before implementation, inspect the exact board and document:

- ESP32 variant.
- Available GPIO pins.
- Flash capacity and available RAM.
- Supported camera-driver options.
- Programming and debugging interface.
- Board input-voltage requirements.
- Power-regulator characteristics.
- Any GPIO restrictions relevant to camera timing or startup.

Do not assume that every ESP32 development board has the same memory, pinout, or camera-capture capabilities.

## 3.2 OV7670 camera module

**Selected component:** OV7670 camera module.

The OV7670 is the selected image sensor for the initial prototype.

Its relevant characteristics include:

- Image resolution commonly reaching VGA, 640 × 480 pixels.
- Parallel image-data output.
- SCCB control interface, similar to I²C.
- Multiple image-data pins and timing signals.
- No assumption of onboard JPEG compression.

The camera's control interface must not be confused with its image-data interface. The OV7670 does not send image frames over SPI merely because a breakout board supports a separate control interface.

### Camera implementation requirements

Before writing the final firmware:

1. Identify the exact camera-module variant and pinout.
2. Confirm the module's required supply voltage and logic levels.
3. Verify the required clock and synchronization signals.
4. Confirm whether the module includes a FIFO buffer or other supporting circuitry.
5. Determine whether the exact ESP32 board can capture the parallel image stream reliably.
6. Identify a compatible camera driver and firmware framework.
7. Check the available RAM and image-buffer requirements.
8. Produce a documented wiring and GPIO assignment table.
9. Determine the lowest reliable resolution for initial testing.
10. Verify that the resulting image can be transferred and decoded correctly.

Start with a low resolution such as QQVGA, 160 × 120 pixels, or another resolution supported by the actual driver. Increase the resolution only after reliable capture is demonstrated.

The OV7670's image quality and resolution may limit OCR accuracy, especially for small text, long distances, poor lighting, and angled documents. Test the camera under realistic conditions and document its limitations.

Do not assume that a driver designed for an OV2640 will work with an OV7670.

## 3.3 Lithium-polymer battery

**Selected component:** Single-cell lithium-polymer battery, 3.7 V nominal, 1000 mAh.

The battery supplies portable power to the prototype.

The power design must account for:

- Nominal voltage of 3.7 V.
- Fully charged voltage, typically approximately 4.2 V.
- Permitted discharge voltage.
- Maximum safe discharge current.
- ESP32 current peaks during Wi-Fi transmission.
- Camera power consumption.
- Regulator efficiency.
- Battery protection.
- Realistic operating time.

Do not connect the battery directly to a power input unless that input is verified to accept the battery's entire voltage range.

The 1000 mAh rating does not establish the final operating time. Runtime must be estimated using measured or justified current consumption for the complete device.

## 3.4 TP4056 USB-C charging module

**Selected component:** TP4056 lithium-battery charging module with USB Type-C connector.

The module is intended to charge the single-cell battery from a suitable USB power source.

The TP4056 is a battery charger, not a complete power-management system. Its presence does not automatically provide a regulated output suitable for every ESP32 board or guarantee safe simultaneous charging and operation.

Before connecting the circuit:

1. Verify the exact TP4056 module and its schematic.
2. Determine whether battery-protection circuitry is included.
3. Identify the battery and load terminals.
4. Verify the charging-current setting against the battery specifications.
5. Determine whether the module supports simultaneous charging and powering of the electronics.
6. Add a suitable regulator or converter if required.
7. Confirm the ESP32 board's permitted input voltage.
8. Test the power circuit with a multimeter before attaching the camera or operating the ESP32.

Do not assume that the module's USB-C connector means it has advanced USB-C power management.

The charging circuit must be validated separately from the normal operating circuit. Early charging tests must be supervised.

## 3.5 Earbuds

**Selected component:** The user's existing compatible wireless earbuds.

The earbuds provide the initial audio interface for VEO.

They are intended to support:

- Listening to OCR results.
- Hearing AI-generated explanations and summaries.
- Hearing translations and other responses.
- Asking questions through the earbud microphone when supported.
- Hands-free follow-up interaction.

The earbuds will connect to the companion phone using the phone's supported Bluetooth audio connection.

**In the initial MVP, the earbuds do not connect directly to the ESP32.** The phone manages audio input and output, while the ESP32 remains responsible for camera capture and image transmission.

The specific earbud model has not yet been established. Therefore, the software must verify microphone routing, playback, and speech-recognition behavior on the actual target phone and earbuds.

## 3.6 Companion phone

The phone acts as the initial user-interaction hub.

It is responsible for:

- Running the companion interface.
- Receiving typed or spoken commands.
- Using the earbud microphone or phone microphone.
- Initiating image capture through the backend and ESP32.
- Displaying OCR and AI results.
- Playing spoken responses through the connected earbuds.
- Managing language preferences and interaction controls.
- Showing connection and processing status.

The phone does not need to perform all AI inference locally. Heavy processing can remain on the backend.

## 3.7 Supporting components

Inspect the existing hardware inventory before purchasing anything else.

Potentially necessary supporting components include:

- A voltage regulator or DC-DC converter.
- Battery protection, if not already included.
- Suitable camera wiring and connectors.
- A prototype board.
- A power switch.
- A USB-to-serial adapter if the ESP32 cannot be programmed directly.
- A multimeter.
- A suitable enclosure.

Do not purchase a microSD module solely to store AI models. Large AI models run on the backend, not on the ESP32.

# 4. Overall System Architecture

VEO must use a distributed architecture with four primary layers:

1. Wearable hardware and firmware.
2. Wireless communication.
3. Backend and AI processing.
4. Companion phone and earbud interaction.

The main image-processing workflow is:

**User requests a capture → phone sends a capture command → ESP32 captures an image → ESP32 transmits the image over Wi-Fi → backend receives and validates the image → OCR extracts readable text → AI interprets the content if needed → backend returns a structured response → phone displays the result and reads it aloud through the earbuds.**

The main voice-interaction workflow is:

**User speaks through the earbud microphone or phone microphone → phone converts speech to text → the request is sent to the backend → the system determines whether a new image is required → the ESP32 captures an image if requested → the backend processes the request → the phone receives the response → text-to-speech plays the answer through the earbuds.**

The system must handle failures at every stage. It must not indicate that a capture, upload, OCR operation, AI request, or audio response succeeded unless that operation actually succeeded.

# 5. Hands-Free Earbud Interaction

Hands-free interaction is a core product requirement, not an optional accessory feature.

The user should be able to request information and listen to the answer without continuously interacting with the phone's screen.

## 5.1 Voice input

The phone should obtain speech through the connected earbuds' microphone when the device and software support it. If the earbud microphone is unavailable, the phone microphone can be used as a fallback.

The system must support commands such as:

- "Read this."
- "Read the text."
- "Explain this."
- "Summarize this."
- "Translate this."
- "What does this sign say?"
- "Read the important information."
- "What is the total amount?"
- "Explain the last thing I captured."
- "Repeat that."
- "Ask a question about the image."

The command-handling system should distinguish between a command requiring a new image and a follow-up question about an image already captured.

For example, "Read this" should initiate a new capture if necessary, while "What does the second paragraph mean?" should use the existing capture when it contains sufficient information.

If the system cannot confidently determine which action the user intends, it should ask a short clarification question through the earbuds or companion interface.

## 5.2 Speech recognition

The initial implementation may use a supported browser speech-recognition API if the companion web application can reliably access the required microphone.

However, browser support, background behavior, permissions, language availability, and Bluetooth microphone routing vary by platform.

The implementation must test the target phone and operating system.

If the web application cannot reliably provide the required hands-free experience, use a native companion application or another compatible audio implementation. Do not promise continuous background voice recognition based solely on browser support.

A text-input fallback must remain available during development.

## 5.3 Spoken output

The phone must read VEO's responses aloud through the connected earbuds.

The application should support:

- Reading extracted text.
- Reading concise AI summaries.
- Reading explanations.
- Reading translations.
- Answering follow-up questions aloud.
- Repeating the last response.
- Pausing and stopping speech.
- Displaying the spoken answer as text.

Responses should be concise by default. If the user asks for a complete transcription, the application should offer to read the full extracted text.

The user must be able to interrupt or stop playback when supported by the target platform.

Use the phone's supported text-to-speech facilities for the first MVP. A hosted speech service can be considered later if the required languages or voice quality are not available locally.

## 5.4 Conversation context

The system should maintain a limited, temporary conversation context so follow-up questions can refer to the most recent capture.

For example:

1. User: "Read this."
2. VEO captures an image and extracts its text.
3. VEO reads the text through the earbuds.
4. User: "Summarize it."
5. VEO summarizes the previously captured content.
6. User: "Translate the summary into Arabic."
7. VEO reads the Arabic translation.

The initial implementation should retain only the information needed for the active interaction. Conversation and image retention must follow the privacy requirements described later.

Do not add a vector database, long-term visual memory, or a complex agent framework to implement this basic conversational context.

# 6. Wearable Firmware

The ESP32 firmware must be implemented for the exact board and verified camera configuration.

Use Arduino with PlatformIO if the selected OV7670 driver supports it. If hardware testing shows that another supported framework is necessary, document the evidence and use the compatible option.

Organize firmware into modules for:

- Camera initialization.
- Image capture.
- Image-buffer management.
- Wi-Fi connection.
- Network communication.
- Device status.
- Configuration.
- Error handling.

## 6.1 Camera initialization

The firmware must:

- Configure the required camera registers.
- Initialize GPIO pins and timing signals.
- Set a supported resolution and pixel format.
- Allocate buffers safely.
- Detect camera initialization errors.
- Report readiness accurately.

## 6.2 Capture control

The first version should capture images on demand rather than continuously streaming video.

The capture sequence must:

1. Receive a capture command.
2. Check camera readiness.
3. Capture a frame.
4. Validate the captured buffer.
5. Prepare the frame for transmission.
6. Transmit it to the backend.
7. Release or reuse buffers safely.
8. Return a clear operation status.

The firmware must prevent buffer overruns, invalid memory access, and uncontrolled memory allocation.

## 6.3 Wi-Fi communication

Use Wi-Fi to connect the ESP32 to the same reachable network as the backend or to another network configuration that allows secure communication between them.

Implement:

- Network configuration.
- Connection-status monitoring.
- Request timeouts.
- Bounded retry behavior.
- HTTP status handling.
- Network error reporting.
- Safe handling of failed transmissions.

Do not expose backend secrets in firmware.

## 6.4 Image transmission

Determine the actual frame format before implementing image transfer.

The backend must receive enough information to decode the image, including dimensions and pixel format.

Use an appropriate binary or multipart transport format. Avoid converting image data into an unnecessarily large textual representation.

If the camera produces raw pixel data, implement the required decoding or encoding step based on the actual format and available resources.

Do not assume a raw camera buffer is a valid JPEG or PNG image.

# 7. Backend and AI Processing

The backend runs on a development computer initially and can later be deployed to a secure cloud environment.

Use Python and FastAPI for the initial backend.

The backend should be organized into modules for:

- API routes.
- Image validation and decoding.
- Image preprocessing.
- OCR.
- AI interpretation.
- Speech-related helpers, if needed.
- Conversation context.
- Response formatting.
- Configuration.
- Logging and error handling.

The backend receives image data and user requests, processes them, and returns structured results.

## 7.1 Image upload endpoint

Implement a versioned API, such as `/api/v1`, with an image-upload operation.

The operation must:

- Validate the request.
- Validate image dimensions and pixel format.
- Reject malformed or excessively large payloads.
- Decode the image correctly.
- Assign a request identifier.
- Invoke the required processing pipeline.
- Return a structured response or a clear error.

The exact API division may be adjusted to avoid unnecessary complexity. For example, OCR can initially run as part of image-upload processing rather than being exposed as a separate public endpoint.

## 7.2 Image preprocessing

Use OpenCV where appropriate for:

- Image decoding.
- Grayscale conversion.
- Contrast adjustment.
- Noise reduction.
- Resizing.
- Thresholding.
- Text-region preparation.
- Other transformations demonstrated to improve OCR performance.

Do not apply every transformation automatically. Evaluate the actual camera output and select preprocessing methods based on measured results.

Retain the image temporarily in memory when needed for processing. Permanent image storage must be disabled by default.

# 8. OCR — Reading Text from Images

OCR converts text visible in an image into machine-readable text.

Use PaddleOCR as the initial OCR engine, provided that the selected model packages and deployment environment support the required languages.

OCR must run on the backend, not the ESP32.

The OCR pipeline should:

1. Receive and validate an image.
2. Preprocess the image if necessary.
3. Detect text regions.
4. Recognize text.
5. Preserve reading order when supported.
6. Return extracted text.
7. Include confidence information when available.
8. Identify unclear or unreadable content.

The initial target languages are English and Arabic.

Test printed text at different distances, lighting conditions, angles, and font sizes. Because the OV7670 has limited resolution, the project must document which types of text it can read reliably.

The system must distinguish between an image containing no readable text and an image whose text is too blurry or small to recognize.

If recognition quality is insufficient, VEO should tell the user that the text could not be read clearly and suggest capturing the image again.

Never invent missing words or numbers.

# 9. AI Interpretation and Natural-Language Question Answering

OCR extracts text, but VEO must also help the user understand that text.

Use a suitable hosted vision-language model API for image interpretation and a suitable language-model API for tasks involving extracted text.

Keep provider-specific logic behind a modular interface so the model provider can be replaced without redesigning the entire backend.

Supported tasks should include:

- Reading captured text aloud.
- Explaining a document in simple English.
- Summarizing a page.
- Translating extracted text.
- Answering questions about captured content.
- Extracting dates, names, amounts, or other relevant details.
- Explaining signs, menus, labels, and other readable information.

Do not call an expensive AI model when ordinary OCR results and simple program logic are sufficient.

If a request requires information from the image that OCR cannot capture, use a vision-capable model only when the image is available in a suitable format and the selected API supports it.

## 9.1 Reliability requirements

The AI layer must:

- Avoid inventing information.
- Preserve important numbers, dates, names, and amounts.
- State when information is unclear.
- Separate text read from the image from AI-generated interpretation.
- Ask for a clearer capture when necessary.
- Avoid claiming that information has been independently verified when it has not.

For medical, legal, or financial information, the system must communicate uncertainty and avoid presenting AI-generated interpretations as authoritative professional decisions.

# 10. Companion Application

Build a responsive companion web application using React and TypeScript.

The application is initially intended to run on the user's phone, while also supporting desktop-browser development.

It must serve as the connection between the user, the ESP32, the backend, and the earbuds.

The initial interface should contain:

1. VEO branding and application title.
2. ESP32 connection status.
3. Backend connection status.
4. A capture-image control.
5. Processing and loading states.
6. An OCR text display area.
7. An AI answer display area.
8. A question-input field.
9. A microphone control when supported.
10. Text-to-speech playback controls.
11. English and Arabic language settings.
12. Error messages and retry controls.
13. A control to start a new capture.
14. A control to repeat the last spoken answer.
15. A way to stop or interrupt speech playback.

The interface should be clean, minimal, and optimized for quick interaction on a phone.

The interface must never show a successful capture or answer before the relevant operation has succeeded.

If the camera is offline, the backend is unreachable, or the audio service is unavailable, show a clear status and provide a suitable fallback.

# 11. API Design

Use a versioned API prefix such as `/api/v1`.

Implement and document the operations actually needed by the application, including:

- Health checking.
- Device and connection status.
- Image capture requests or upload.
- OCR processing.
- AI question answering.
- Conversation context for follow-up questions.
- Structured results and error responses.

The exact endpoint structure should remain simple. Do not create unnecessary endpoints solely to make the architecture appear more sophisticated.

Every request must have validated inputs and predictable outputs.

Use JSON for structured metadata and results. Use a suitable binary or multipart format for image payloads.

Document request formats, response formats, timeouts, error codes, and setup requirements.

# 12. Privacy and Security

VEO captures information from the user's surroundings and may process sensitive documents. Privacy must be part of the architecture from the beginning.

Requirements:

- Capture only when the user requests it or explicitly enables an approved capture mode.
- Do not continuously upload images in the background.
- Do not store images permanently by default.
- Do not store audio recordings by default.
- Keep API keys and passwords out of frontend code and firmware.
- Store backend secrets in environment variables.
- Validate image uploads and API requests.
- Use HTTPS for production and communication across untrusted networks.
- Do not expose an unauthenticated development server to the public internet.
- Avoid logging image contents, sensitive OCR text, or private conversations unnecessarily.
- Provide clear feedback when capturing or processing.
- Allow the user to stop speech playback.
- Limit retained conversation context to what is needed for the active interaction.
- Explain when an external AI service receives image or text data.

Do not describe an insecure local development configuration as production-ready.

# 13. Performance and Resource Constraints

The ESP32 is a constrained embedded device.

The design must account for:

- Limited RAM.
- Limited flash storage.
- Camera buffer requirements.
- Wi-Fi current peaks.
- Camera timing.
- Image-transfer bandwidth.
- Network latency.
- Disconnections.
- Battery capacity.

OCR, large language models, and vision-language models must run on the backend or another suitable processing device, not on the ESP32.

The initial implementation should use single-frame capture rather than continuous video. Real-time scene understanding and continuous visual streaming are future capabilities.

The system should minimize unnecessary AI requests and keep spoken responses short enough to be practical through earbuds.

# 14. Power Management

Create and validate a complete power design before connecting the battery, TP4056 module, camera, and ESP32.

Document:

- ESP32 input-voltage requirements.
- Camera supply requirements.
- Battery voltage range.
- Regulator output and current capacity.
- Expected maximum load and transient current.
- Battery-protection arrangements.
- Charging-current configuration.
- Whether simultaneous charging and operation are supported.
- Power-switch implementation.
- Low-battery monitoring, if available.

The regulator must tolerate ESP32 Wi-Fi current peaks without causing resets or unstable operation.

Measure current during idle, capture, image transmission, and any additional supported operations. Use these measurements to estimate realistic battery life.

Do not promise a specific runtime until the assembled device has been tested.

# 15. Physical Design and Wearability

VEO is intended eventually to become a glasses-based wearable assistant.

The first prototype does not need to fit entirely inside the glasses frame. Its goal is to demonstrate reliable image capture and the complete AI interaction workflow.

For initial tests:

- Position the camera toward the user's forward field of view.
- Secure the camera and wiring.
- Keep the development board and battery in a separate enclosure if necessary.
- Protect exposed electrical contacts.
- Avoid excessive weight on the glasses.
- Keep electrical components and wiring away from the eyes and skin.
- Use a safe enclosure that does not damage or overheat the battery.
- Allow the user to wear the earbuds comfortably while operating the prototype.

The OV7670 module and ESP32 development board may be too large for a final integrated glasses frame. The initial physical arrangement is a proof of concept.

Miniaturization, custom PCB design, optimized battery placement, improved optics, and a custom frame can be considered after the core system works.

# 16. Recommended Technology Stack

Use the following stack, subject to hardware compatibility checks.

## Embedded system
- Existing ESP32 development board.
- OV7670 camera module.
- Arduino framework with PlatformIO if the verified driver supports it.
- Compatible camera driver.
- Wi-Fi.
- HTTP-based image communication.

## Backend
- Python.
- FastAPI.
- Uvicorn.
- OpenCV.
- PaddleOCR, with English and Arabic support verified.
- A hosted vision-language model API when image interpretation is needed.
- A language-model API for text-based questions when appropriate.
- Pydantic or equivalent request validation.
- Environment variables for configuration and secrets.

## Companion application
- React.
- TypeScript.
- Responsive CSS.
- Fetch or an equivalent HTTP client.
- Browser speech recognition and text-to-speech where supported.
- English and Arabic localization.
- Right-to-left support for Arabic.

## Audio
- Existing compatible wireless earbuds.
- Phone-managed Bluetooth audio.
- Earbud microphone when available.
- Phone microphone as a fallback.
- Device-supported speech recognition and text-to-speech, or compatible external services when required.

## Development
- VS Code.
- PlatformIO.
- Python virtual environment.
- Git.
- API testing and documentation tools.
- Serial debugging for the ESP32.

Do not add a database, vector database, RAG pipeline, agent framework, or complex orchestration layer unless a concrete feature requires it.

# 17. Development Phases

Implement the project in the following order.

## Phase 1 — Hardware feasibility and electrical validation

- Confirm the exact ESP32 board.
- Confirm the exact OV7670 module and pinout.
- Verify driver compatibility.
- Check GPIO and RAM requirements.
- Document the camera wiring.
- Verify the battery and TP4056 module.
- Design the regulated power path.
- Validate voltage and polarity.

**Completion criterion:** A documented, electrically safe design and a confirmed way to capture images with the selected camera and board.

## Phase 2 — Camera capture

- Initialize the camera.
- Start at a low resolution.
- Capture a real frame.
- Verify the captured data.
- Transfer the image to a computer.
- Confirm that the image can be decoded and viewed.

**Completion criterion:** A valid image is captured by the actual OV7670 and received by a computer.

## Phase 3 — Wi-Fi image transmission

- Connect the ESP32 to Wi-Fi.
- Create the image-upload endpoint.
- Transmit the frame to the backend.
- Validate image metadata.
- Handle failures and retries.

**Completion criterion:** A real camera image reaches the backend and can be decoded correctly.

## Phase 4 — OCR

- Configure the OCR engine.
- Process captured images.
- Extract text.
- Return recognized text and confidence information.
- Test English and Arabic examples.
- Document limitations.

**Completion criterion:** VEO can extract text from a documented set of real captured images.

## Phase 5 — AI interpretation

- Connect a suitable model API.
- Implement explanations and summaries.
- Implement questions about captured content.
- Add translation where supported.
- Handle uncertainty and failed requests.
- Keep API secrets on the backend.

**Completion criterion:** A user can ask a question about a real captured image and receive a useful answer.

## Phase 6 — Companion application

- Build the React and TypeScript interface.
- Show device and backend status.
- Add capture and processing controls.
- Display OCR and AI results.
- Add question input.
- Add language controls.
- Implement clear error states.

**Completion criterion:** The entire image-to-answer workflow can be completed from the companion interface.

## Phase 7 — Earbud interaction

- Connect the target phone to the user's wireless earbuds.
- Verify microphone routing.
- Implement speech recognition.
- Add spoken commands.
- Implement text-to-speech playback.
- Add pause, stop, and repeat controls.
- Add a phone-microphone fallback.
- Test follow-up questions using the previous capture.
- Verify English and Arabic speech support on the target device.

**Completion criterion:** The user can issue a supported spoken command, obtain an answer from VEO, and hear the response through the connected earbuds.

If browser restrictions prevent reliable microphone access or hands-free operation, document the issue and evaluate a native companion application.

## Phase 8 — Battery-powered operation

- Integrate the validated power circuit.
- Test startup and shutdown.
- Measure current consumption.
- Test image capture and transmission on battery power.
- Check operation at different charge levels.
- Test charging separately.

**Completion criterion:** The system operates reliably on battery power without unexpected resets or unsafe electrical behavior.

## Phase 9 — Wearable prototype

- Mount the camera in a stable position.
- Secure the development board, battery, and wiring.
- Test image alignment while wearing the prototype.
- Evaluate comfort, weight, and battery placement.
- Test the complete capture-to-earbud workflow in realistic conditions.
- Document changes required for miniaturization.

**Completion criterion:** A user can wear the prototype, capture useful images, and hear the results through the earbuds.

# 18. Testing and Acceptance Criteria

The MVP is not complete merely because the software compiles or the interface looks polished.

The system must demonstrate:

1. Successful initialization of the exact ESP32 board.
2. Successful capture from the actual OV7670.
3. Correct decoding of the captured image.
4. Wi-Fi transmission to the backend.
5. Image validation and preprocessing.
6. OCR on real captured images.
7. Structured OCR results.
8. Relevant AI answers about captured information.
9. A functioning companion interface.
10. Spoken responses through the connected earbuds.
11. Speech recognition using the earbud microphone or documented fallback.
12. Follow-up questions about the most recent capture.
13. Clear errors when the camera, network, backend, OCR, AI, or audio component fails.
14. Battery-powered operation using the actual power circuit.
15. No exposed API secrets in frontend code or firmware.
16. No reliance on fabricated images or simulated AI responses.
17. Reproducible setup and testing instructions.

Document remaining limitations, especially camera compatibility, OCR accuracy, audio support, latency, and battery life.

# 19. Suggested Repository Structure

Use the following structure as a starting point. Do not create unnecessary empty folders before the corresponding features are implemented.

    veo/
    ├── firmware/
    │   ├── platformio.ini
    │   ├── src/
    │   │   ├── main.cpp
    │   │   ├── camera/
    │   │   ├── capture/
    │   │   ├── network/
    │   │   └── config/
    │   └── README.md
    │
    ├── backend/
    │   ├── app/
    │   │   ├── main.py
    │   │   ├── api/
    │   │   ├── services/
    │   │   │   ├── image_processing.py
    │   │   │   ├── ocr_service.py
    │   │   │   ├── ai_service.py
    │   │   │   └── conversation_service.py
    │   │   ├── schemas/
    │   │   ├── core/
    │   │   └── tests/
    │   ├── requirements.txt
    │   └── .env.example
    │
    ├── frontend/
    │   ├── src/
    │   │   ├── components/
    │   │   ├── pages/
    │   │   ├── services/
    │   │   ├── hooks/
    │   │   ├── types/
    │   │   └── i18n/
    │   ├── package.json
    │   └── README.md
    │
    ├── docs/
    │   ├── architecture.md
    │   ├── hardware.md
    │   ├── wiring.md
    │   ├── api.md
    │   ├── audio.md
    │   └── testing.md
    │
    ├── .gitignore
    └── README.md

# 20. Documentation Requirements

Maintain a main README containing:

- Project purpose.
- Architecture.
- Selected hardware.
- Required software.
- Hardware compatibility findings.
- Wiring and power requirements.
- Firmware setup and upload instructions.
- Backend setup instructions.
- Frontend setup instructions.
- Environment-variable configuration.
- How to run the complete system.
- How to test image capture, OCR, AI interpretation, and earbud interaction.
- Known limitations.
- Troubleshooting.
- Completed and incomplete features.

The hardware documentation must identify the exact board, camera pinout, voltage requirements, regulator design, battery protection, and charging behavior.

The audio documentation must explain the supported phone, browser or application, microphone routing, speech-recognition behavior, text-to-speech configuration, and known limitations.

Never document an unverified capability as confirmed.

# 21. Future Features — Not Required for the Initial MVP

Keep the architecture extensible for:

- A dedicated microphone and speaker on the glasses.
- Direct Bluetooth audio support, if appropriate hardware is added.
- A smaller custom PCB.
- A more compact camera better suited to glasses.
- Higher-resolution capture.
- Improved OCR and multilingual performance.
- Lower-latency AI processing.
- Object recognition and scene description.
- More advanced voice interaction.
- Longer-term conversational memory.
- Offline processing for selected tasks.
- Battery monitoring.
- A custom glasses frame.
- Further accessibility features.

These features are not required to demonstrate the initial product. Do not implement them before the core workflow is stable.

# 22. Instructions to the AI Development Tool

Act as a senior embedded-systems engineer, computer-vision engineer, backend developer, AI application architect, and audio-interaction engineer.

Help build VEO incrementally as a real physical product.

Follow these requirements:

1. Inspect existing files and implementations before modifying them.
2. Begin with the exact ESP32 and OV7670 compatibility investigation.
3. Do not invent hardware specifications, GPIO assignments, electrical connections, or driver support.
4. Clearly separate confirmed facts from assumptions.
5. Do not implement firmware based on an unverified camera interface.
6. Do not assume that the OV7670 uses SPI for image transfer.
7. Do not assume that the TP4056 safely powers the ESP32 or supports load sharing.
8. Keep heavy AI processing on the backend.
9. Implement the phone as the initial audio bridge between VEO and the earbuds.
10. Do not assume that the earbuds connect directly to the ESP32.
11. Verify microphone routing, speech-recognition support, and text-to-speech behavior on the target phone.
12. Keep API keys and backend secrets out of frontend code and firmware.
13. Use real images and real processing during integration tests.
14. Implement one phase at a time.
15. Explain important files, modules, and design decisions.
16. Provide exact setup, build, upload, and testing commands.
17. Run available tests before claiming that a feature works.
18. Clearly distinguish software simulations from tests requiring physical hardware.
19. Avoid unnecessary technologies and architectural complexity.
20. Maintain documentation as implementation decisions are made.
21. Do not silently replace the selected hardware.
22. If the selected hardware is infeasible, explain the evidence and the smallest necessary change before implementing an alternative.
23. Do not attempt to generate the entire application in one enormous step.
24. Establish a reliable foundation and validate it before proceeding.

# 23. First Task for the AI Development Tool

Do not begin by generating the complete application.

First, prepare a hardware feasibility report for the exact selected setup:

- Existing ESP32 development board, exact model to be confirmed.
- OV7670 camera module, exact variant to be confirmed.
- 3.7 V, 1000 mAh lithium-polymer battery.
- TP4056 USB-C charging module.
- Existing wireless earbuds.
- Companion phone, operating system, and browser or application to be confirmed.

The report must cover:

- Camera-driver compatibility.
- Camera pin requirements.
- Available RAM and buffer limitations.
- Supported image formats.
- Realistic initial capture resolution.
- Wi-Fi image-transfer feasibility.
- Complete battery power path.
- Charging and battery-protection requirements.
- Earbud microphone and audio-output feasibility.
- Phone and browser restrictions affecting hands-free interaction.

Clearly separate confirmed facts from assumptions.

Then provide the smallest practical hardware test plan, followed by the first implementation task.

The ultimate goal is a functioning VEO prototype that captures real visual information, transmits it to an AI-enabled backend, extracts and explains the information, and delivers the result through the user's wireless earbuds.

Build the real product step by step. Verify critical assumptions, prioritize a working end-to-end demonstration, and do not add complexity without a concrete requirement.
