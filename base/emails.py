import logging
import os

import requests
from django.conf import settings
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

logger = logging.getLogger(__name__)

SENDER = {'name': 'StudyBuddy', 'email': 'anubratabhattacharyya81@gmail.com'}

IDEAS = [
    {'art': 'rooms', 'title': 'Walk into a room', 'path': '/all-rooms/', 'action': 'See who is studying',
     'text': 'Each room has one topic, a live chat and a shared timer. Join one, or open your own and invite friends.'},
    {'art': 'focus', 'title': 'Start a 25-minute timer', 'path': '/focus/', 'action': 'Start focusing',
     'text': 'Work for one block, then take a short break. The countdown stays in the top bar while you move around.'},
    {'art': 'cards', 'title': 'Make five flashcards', 'path': '/flashcards/', 'action': 'Make a deck',
     'text': "Say how well you knew each one. Hard cards come back soon, easy ones later, so you revise what's slipping."},
]
EXTRAS = [[
    {'title': 'Chats and groups', 'path': '/chats/', 'text': 'Voice messages, polls, photos, videos and notes.'},
    {'title': 'Study planner', 'path': '/study-planner/', 'text': "Lay out your day and see what's next."},
], [
    {'title': 'Insights', 'path': '/insights/', 'text': 'Your hours, streaks and best time of day.'},
    {'title': 'Your profile', 'path': '/update-user/', 'text': 'Add a picture so friends can spot you.'},
]]


def send_email_brevo_api(subject, to_email, html_content, text_content=None, user=None):
    api_key = os.environ.get('BREVO_API_KEY')
    if not api_key:
        logger.error('BREVO_API_KEY is not set, so no email was sent')
        return {'success': False, 'error': 'API key not configured'}
    data = {'sender': SENDER, 'to': [{'email': to_email, 'name': getattr(user, 'username', None) or 'StudyBuddy member'}],
            'subject': subject, 'htmlContent': html_content}
    if text_content:
        data['textContent'] = text_content
    try:
        r = requests.post('https://api.brevo.com/v3/smtp/email', json=data, timeout=30,
                          headers={'accept': 'application/json', 'api-key': api_key.strip()})
    except requests.RequestException as e:
        logger.error('Brevo could not be reached: %s', type(e).__name__)
        return {'success': False, 'error': 'Could not reach the email service'}
    if r.status_code == 201:
        return {'success': True}
    logger.error('Brevo refused an email: %s %s', r.status_code, r.text[:300])
    return {'success': False, 'error': f'API error: {r.status_code}'}


def build(template, subject, user, site_url=None, **context):
    now = timezone.localtime()
    details = [('Account', user.email), ('Username', user.username),
               ('Requested', f"{now.day} {now:%B %Y}, {now.hour % 12 or 12}:{now:%M %p} (India time)")]
    return render_to_string(f'email/{template}.html', {
        'subject': subject, 'name': user.username or 'there', 'email': user.email, 'details': details,
        'site': site_url or settings.SITE_URL, 'art': f'{settings.SITE_URL}/static/images/email', **context})


def as_text(*parts):
    return '\n\n'.join(parts) + '\n'


def send_verification_email(user, verification_code, site_url=None):
    site = site_url or settings.SITE_URL
    link = site + reverse('verify-email', args=[user.id])
    subject = f'{verification_code} is your StudyBuddy code'
    answers = [
        ("The code isn't working", "Only the newest code works. If you asked for more than one, use the latest email, "
                                   "or choose \"Send a new code\" on the page where you enter it."),
        ("You didn't sign up", "Ignore this email. The account can't be opened without the code."),
        ('Keeping your account safe', 'Never share this code. Only enter it on the StudyBuddy website.'),
    ]
    html = build('verify', subject, user, site_url, code=str(verification_code), link=link, ideas=IDEAS, extras=EXTRAS, answers=answers)
    text = as_text(f'Hi {user.username}, your window is ready.', f'Your StudyBuddy code is {verification_code}', f'Enter it here: {link}',
                   'THREE GOOD FIRST MOVES', *(f"{i['title']}: {i['text']}\n{site}{i['path']}" for i in IDEAS),
                   'GOOD TO KNOW', *(f'{q}: {a}' for q, a in answers))
    return send_email_brevo_api(subject, user.email, html, text, user)


def send_password_reset_email(user, reset_link, site_url=None):
    subject = 'Choose a new StudyBuddy password'
    steps = [
        ('Open the link', 'It takes you to a page that is only for your account.'),
        ('Choose a new password', 'Use at least 8 characters, not only numbers, and nothing close to your name or email.'),
        ('Log in again', 'Your old password stops working, and every device that was logged in is signed out.'),
    ]
    answers = [
        ('The link has expired', 'Ask for a new one from the login page. It takes a few seconds.'),
        ('Making a password you can remember', 'Three or four unrelated words are easier to remember than a short jumble, and harder to guess.'),
        ('Your rooms, chats and cards', 'Nothing else changes. Everything will be where you left it.'),
    ]
    html = build('reset', subject, user, site_url, link=reset_link, steps=steps, answers=answers)
    text = as_text(f"Here's a new key, {user.username}.", f'Choose a new password here. The link works once, for the next 24 hours:\n{reset_link}',
                   "Didn't ask for this? Your password is still the same, and you can ignore this email. Don't forward it.",
                   'WHAT HAPPENS NEXT', *(f'{n}. {t}: {d}' for n, (t, d) in enumerate(steps, 1)))
    return send_email_brevo_api(subject, user.email, html, text, user)
