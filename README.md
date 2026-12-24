🚀 Live Demo
Experience StudyBuddy live: https://studybuddy-theta-seven.vercel.app

📋 Table of Contents
Overview

✨ Features

🛠️ Tech Stack

📸 Screenshots

🚀 Getting Started

📁 Project Structure

💬 Core Features

📱 Mobile Responsiveness

🔧 Configuration

🚢 Deployment

🤝 Contributing

📄 License

📞 Contact

📖 Overview
StudyBuddy is a modern, real-time communication platform designed specifically for students and learners. It combines the functionality of study groups with instant messaging, creating a seamless environment for collaborative learning. Whether you're looking for a study partner, want to discuss complex topics, or need a dedicated space for group projects, StudyBuddy has you covered.

✨ Features
🏠 Core Platform
🔐 Secure Authentication - Email-based signup/login with email verification

👤 User Profiles - Customizable profiles with avatars and bios

🔍 Advanced Search - Search rooms by topic, name, or description

📊 Activity Feed - Real-time feed of all platform activities

📚 Study tools
⏱️ Focus timer - Follows you across pages and logs every finished session

🗓️ Planner - Week and month view of study plans

🃏 Flashcards - Decks that bring cards back just before you would forget them

📈 Insights - Weekly goal, best study hours, streaks, subjects, and a picture of your week to share

💬 Study rooms
📝 Topic rooms with replies, reactions, pinned messages, likes and live participants

💌 Chats and groups
👥 One-to-one chats and groups with admins and invite links

✅ Sent, delivered and read ticks, typing, online and last seen

🎙️ Voice messages, photos and files, polls, and "Study together now" shared timers

↩️ Reply, react, edit, forward, star, pin, search, and delete for me or everyone

📥 Archive, mute, unread filter, drafts and chat colours

🔔 Notifications
📨 Live alerts for follows, likes, comments and messages, with filters

🎨 Look and feel
🏞️ Eight study places - Observatory, monsoon window, chalkboard, gulmohar tree, notebook, old library, night train and kite season. A new one opens at each login (this can be turned off)

🪟 A living logo - It hops, winks and changes colour as you move around

♿ Respects the system's reduced motion setting, and scenery can be switched off

📱 Works on phones, tablets and desktops

🛠️ Tech Stack
Backend
Django (v6.0) - High-level Python web framework

Django Channels - WebSocket support for real-time features

Redis - Channel layer for WebSocket communication

PostgreSQL - Production database

SQLite - Development database

Frontend
HTML5/CSS3 - Semantic markup and modern styling

JavaScript - Dynamic interactions and real-time updates

CSS Variables - Theming and consistent design language

WebSockets - Real-time bidirectional communication

Authentication & Email
Django Auth - Built-in authentication system

Email Verification - 6-digit code verification

Password Reset - Secure password recovery

Brevo - Email delivery

Deployment
Vercel - Hosting, with Neon Postgres, Upstash Redis and private Vercel Blob storage

Gunicorn/Daphne - ASGI server for WebSocket support

WhiteNoise - Static file serving

Additional Libraries
Pillow - Image processing

python-decouple - Environment variable management

django-cors-headers - CORS handling

djangorestframework - API endpoints

channels-redis - Redis channel layer

📸 Screenshots
Home Page	Chat Interface	Profile Page
https://screenshots/home.png	https://screenshots/chat.png	https://screenshots/profile.png
Notifications	Room View	Mobile View
https://screenshots/notifications.png	https://screenshots/room.png	https://screenshots/mobile.png
🚀 Getting Started
Prerequisites
Python 3.11+

Redis (for WebSocket support)

Git

Installation
Clone the repository

bash
git clone https://github.com/anubrr21/Studybud.git
cd Studybud
Create and activate virtual environment

bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
Install dependencies

bash
pip install -r requirements.txt
Set up environment variables
Create a .env file in the root directory:

env
SECRET_KEY=your-secret-key
DEBUG=True
DATABASE_URL=sqlite:///db.sqlite3
REDIS_URL=redis://localhost:6379

# Email (Resend)
RESEND_API_KEY=your-resend-api-key

# Cloudinary (Optional)
CLOUDINARY_CLOUD_NAME=your-cloud-name
CLOUDINARY_API_KEY=your-api-key
CLOUDINARY_API_SECRET=your-api-secret
Run migrations

bash
python manage.py migrate
Create superuser (optional)

bash
python manage.py createsuperuser
Run development server

bash
python manage.py runserver
Access the application

Main site: http://localhost:8000

Admin panel: http://localhost:8000/admin

Run the tests

bash
python manage.py test base.tests

📁 Project Structure
text
Studybud/
├── base/                      # Main application
│   ├── management/             # Custom management commands
│   ├── migrations/             # Database migrations
│   ├── templates/base/         # HTML templates
│   │   ├── home.html
│   │   ├── room.html
│   │   ├── profile.html
│   │   ├── chats.html
│   │   ├── notifications.html
│   │   └── ...
│   ├── static/                 # CSS, JS, images
│   ├── consumers.py            # Study room WebSocket
│   ├── live.py                 # Site-wide WebSocket (chats, presence)
│   ├── messaging.py            # Chat and group rules
│   ├── study.py                # Streaks, XP, flashcards, insights
│   ├── models.py               # Database models
│   ├── views.py                # View functions
│   ├── urls.py                 # URL routing
│   ├── forms.py                # Form classes
│   └── tokens.py               # Token generation
├── studybud/                   # Project configuration
│   ├── settings.py             # Django settings
│   ├── urls.py                 # Main URL config
│   ├── asgi.py                 # ASGI config
│   └── wsgi.py                 # WSGI config
├── templates/                  # Global templates
│   ├── main.html               # Base template
│   └── navbar.html             # Navigation bar
├── static/                     # Static files
├── media/                       # User uploads
├── requirements.txt            # Python dependencies
├── manage.py                   # Django management script
├── README.md                   # This file
└── .env                        # Environment variables
💬 Core Features
Room System
python
# Example: Creating a room
room = Room.objects.create(
    host=request.user,
    topic=topic,
    name="Advanced Django",
    description="Let's master Django together!"
)
Real-time Chat
javascript
// WebSocket connection
const socket = new WebSocket(
    'ws://' + window.location.host + '/ws/live/'
);

// Send message
socket.send(JSON.stringify({
    't': 'send',
    'chat': chatId,
    'body': message
}));
Email Verification
python
# Generate 6-digit code
verification_code = generate_verification_code()
user.email_verification_token = verification_code
user.save()

# Send via Resend
send_verification_email(user, verification_code)
📱 Mobile Responsiveness
StudyBuddy is fully responsive and works seamlessly across all devices:

Desktop: 3-column layout with sidebar

Tablet: 2-column layout with collapsible sidebar

Mobile: Single column with bottom navigation

Touch Support: Swipe gestures, long press for actions

Optimized: Fast loading on all devices

🔧 Configuration
Email Settings (Resend)
python
# settings.py
RESEND_API_KEY = os.environ.get('RESEND_API_KEY')
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.resend.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'resend'
EMAIL_HOST_PASSWORD = RESEND_API_KEY
WebSocket Configuration
python
# settings.py
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {
            "hosts": [os.environ.get("REDIS_URL")],
        },
    },
}
🚢 Deployment
Deploy on Vercel
Connect a Postgres database, a Redis database and a private Blob store to the project

Add environment variables in the Vercel dashboard:

SECRET_KEY

DATABASE_URL

REDIS_URL

BLOB_READ_WRITE_TOKEN

BREVO_API_KEY

Deploy

bash
npx vercel deploy --prod
The build runs build.py, which applies database migrations in production.

🤝 Contributing
Contributions are welcome! Here's how you can help:

Fork the repository

Create a feature branch

bash
git checkout -b feature/amazing-feature
Commit your changes

bash
git commit -m 'Add amazing feature'
Push to the branch

bash
git push origin feature/amazing-feature
Open a Pull Request

Development Guidelines
Follow PEP 8 style guide

Write meaningful commit messages

Add tests for new features

Update documentation as needed

📄 License
This project is licensed under the MIT License - see the LICENSE file for details.

📞 Contact
Anubrata Bhattacharyya

GitHub: @anubrr21

Project Link: https://github.com/anubrr21/Studybud

Live Demo: https://studybuddy-theta-seven.vercel.app

🙏 Acknowledgments
Django Documentation

Django Channels Documentation

Vercel Documentation

All contributors and testers

Made with ❤️ for the study community

⭐ If you found this project helpful, please give it a star on GitHub!
