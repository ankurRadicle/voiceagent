#!/bin/bash

# Voice Agent - ngrok Setup Script
# This script sets up ngrok tunnel for local testing

echo "🚀 Setting up ngrok tunnel for Voice Agent webhooks..."

# Check if ngrok is installed
if ! command -v ngrok &> /dev/null; then
    echo "❌ ngrok is not installed. Please install ngrok first:"
    echo "   Visit: https://ngrok.com/download"
    echo "   Or run: curl -s https://ngrok-agent.s3.amazonaws.com/ngrok.asc | sudo tee /etc/apt/trusted.gpg.d/ngrok.asc >/dev/null && echo \"deb https://ngrok-agent.s3.amazonaws.com buster main\" | sudo tee /etc/apt/sources.list.d/ngrok.list && sudo apt update && sudo apt install ngrok"
    exit 1
fi

# Check if Voice Agent server is running
if ! curl -s http://localhost:8000/health > /dev/null; then
    echo "❌ Voice Agent server is not running on localhost:8000"
    echo "   Please start the server first:"
    echo "   source venv/bin/activate && PYTHONPATH=/var/projects/radicle/voiceagent python app/main.py"
    exit 1
fi

echo "✅ Voice Agent server is running on localhost:8000"

# Start ngrok tunnel
echo "🔗 Starting ngrok tunnel..."
echo "📝 Note: Keep this terminal open. The tunnel will stop when you close it."
echo ""
echo "📋 Setup Instructions:"
echo "1. Copy the HTTPS URL from ngrok output below"
echo "2. Update your .env file: WEBHOOK_BASE_URL=https://your-ngrok-url.ngrok.io"
echo "3. Restart the Voice Agent server"
echo "4. Configure your Twilio phone number webhook URLs"
echo ""
echo "🌐 Webhook URLs that Twilio will call:"
echo "   Voice URL: https://your-ngrok-url.ngrok.io/webhook/voice/{customer_id}"
echo "   Status Callback: https://your-ngrok-url.ngrok.io/webhook/call-status"
echo ""
echo "Starting ngrok tunnel now..."
echo "----------------------------------------"

# Start ngrok on port 8000
ngrok http 8000 --log=stdout