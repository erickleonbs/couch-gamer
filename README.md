# 🎮 Couch Gamer

An interactive, AI-powered TikTok Live gaming companion and real-time commentary bot. It listens to TikTok Live events, captures screen visuals, processes game states, and generates dynamic voice commentary using advanced AI LLMs and Vision streams.

## ✨ Features

- **TikTok Live Event Listener**: Listens to real-time events (comments, gifts, likes, follows) to trigger actions.
- **AI-Powered Vision Stream**: Monitors the screen or camera feed in real-time, analyzing game states and visual cues.
- **Dynamic LLM Commentary**: Leverages Gemini and other advanced LLMs to generate entertaining, context-aware commentary.
- **Audio & Voice Stream**: Outputs generated commentary as real-time audio with custom text-to-speech.
- **Voice Sensor Integration**: Monitors microphone inputs to coordinate bot reactions and user interaction.

## 🛠️ Tech Stack

- **Core**: Python 3.13
- **APIs & Models**: Google Gemini (LLM & Vision)
- **Audio Processing**: PyAudio, Wave, and custom TTS wrappers
- **Event Streaming**: Event Server, WebSocket listeners, Lua scripts (Zombies mode integration)

## 🚀 Getting Started

### Prerequisites

- Python 3.13+
- TikTok Live credentials / room configuration
- Google Gemini API Key

### Installation

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Set up environment variables in a `.env` file (not committed):
   ```env
   GEMINI_API_KEY=your_gemini_api_key
   TIKTOK_ROOM_ID=your_tiktok_room_id
   ```

### Usage

1. Start the event server:
   ```bash
   python event_server.py
   ```

2. Run the main coach mode stream:
   ```bash
   python coach_mode_stream.py
   ```

3. Launch visual processing:
   ```bash
   python vision_stream.py
   ```
