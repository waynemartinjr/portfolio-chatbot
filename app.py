from flask import Flask, request, jsonify, session
from flask_cors import CORS
import os
import re
from groq import Groq
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail
from dotenv import load_dotenv
from datetime import datetime
import secrets

# Load environment variables
load_dotenv('/home/ubuntu/portfolio-chatbot/.env')

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
CORS(app, supports_credentials=True)

# Initialize clients
groq_client = Groq(api_key=os.getenv('GROQ_API_KEY'))
sg = SendGridAPIClient(os.getenv('SENDGRID_API_KEY'))

# Session storage (in production, use Redis or database)
user_sessions = {}

# Connection trigger keywords
CONNECTION_KEYWORDS = ['connect', 'contact', 'reach', 'schedule', 'call', 'meeting', 'meet', 'talk', 'speak', 'interview']

# Conversation states
STATES = {
    'IDLE': 0,
    'AWAITING_NAME': 1,
    'AWAITING_EMAIL': 2,
    'VERIFYING_EMAIL': 3,
    'AWAITING_PHONE': 4,
    'VERIFYING_PHONE': 5,
    'AWAITING_EXTENSION': 6,
    'AWAITING_DIRECT_LINE': 7,
    'AWAITING_ROUTING': 8,
    'AWAITING_COMPANY': 9,
    'VERIFYING_COMPANY': 10,
    'AWAITING_URL': 11,
    'AWAITING_POSITION': 12,
    'VERIFYING_POSITION': 13,
    'AWAITING_JOB_TYPE': 14,
    'AWAITING_LOCATION': 15,
    'AWAITING_JD_QUESTION': 16,
    'AWAITING_JD_TEXT': 17,
    'AWAITING_PAY_TYPE': 18,
    'AWAITING_PAY_AMOUNT': 19,
    'AWAITING_FINAL_REVIEW': 20,
    'AWAITING_CORRECTIONS': 21,
    'AWAITING_CAPTCHA': 22,
    'COMPLETE': 23
}

def validate_phone(phone):
    """Validate phone number format"""
    # Accept xxx-xxx-xxxx or 1-xxx-xxx-xxxx
    pattern = r'^(1-)?(\d{3})-(\d{3})-(\d{4})$'
    return bool(re.match(pattern, phone))

def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return bool(re.match(pattern, email))

def validate_url(url):
    """Validate URL format"""
    pattern = r'^https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
    return bool(re.match(pattern, url))

def get_session_id(request):
    """Get or create session ID"""
    session_id = request.headers.get('X-Session-ID')
    if not session_id:
        session_id = secrets.token_hex(16)
    return session_id

def send_recruitment_alert(data):
    """Send email alert with recruitment details"""
    try:
        email_content = f"""
        <html>
        <body style="font-family: Arial, sans-serif; line-height: 1.8;">
            <h2 style="color: #667eea;">🎯 New Job Opportunity!</h2>
            
            <h3>Recruiter Information:</h3>
            <ul>
                <li><strong>Name:</strong> {data.get('first_name')} {data.get('last_name')}</li>
                <li><strong>Email:</strong> {data.get('email')}</li>
                <li><strong>Phone:</strong> {data.get('phone')}{(' ext. ' + data.get('extension')) if data.get('extension') and data.get('extension') != 'None' else ''}</li>
                <li><strong>Phone Type:</strong> {data.get('phone_type', 'Not specified')}</li>
                {('<li><strong>Routing Instructions:</strong> ' + data.get('routing') + '</li>') if data.get('routing') and data.get('routing') != 'N/A - Direct line' else ''}
                <li><strong>Company:</strong> {data.get('company')}</li>
                <li><strong>Company URL:</strong> <a href="{data.get('url')}">{data.get('url')}</a></li>
            </ul>
            
            <h3>Position Details:</h3>
            <ul>
                <li><strong>Position:</strong> {data.get('position')}</li>
                <li><strong>Type:</strong> {data.get('job_type')}</li>
                <li><strong>Location:</strong> {data.get('location')}</li>
                <li><strong>Compensation:</strong> {data.get('pay_type')} - ${data.get('pay_amount')}</li>
            </ul>
            
            <h3>Job Description:</h3>
            <p>{data.get('job_description', 'Not provided')}</p>
            
            <hr>
            <p><strong>Timestamp:</strong> {datetime.now().strftime('%B %d, %Y at %I:%M %p EST')}</p>
            
            <div style="margin-top: 30px; padding: 20px; background: #e9ecef; border-radius: 5px;">
                <h3>Quick Actions:</h3>
                <p>📅 <a href="{os.getenv('CALENDLY_LINK')}">View Your Calendar</a></p>
                <p>📧 Reply to: {data.get('email')}</p>
                <p>📱 Call: {data.get('phone')}</p>
            </div>
        </body>
        </html>
        """
        
        message = Mail(
            from_email='iamreadyto@hirewaynemartinjr.com',
            to_emails=os.getenv('ALERT_EMAIL'),
            subject=f'🎯 New Job Opportunity: {data.get("position")} at {data.get("company")}',
            html_content=email_content
        )
        response = sg.send(message)
        return True
    except Exception as e:
        print(f"Failed to send alert: {str(e)}")
        return False

def format_summary(data):
    """Format data summary for review"""
    return f"""
Here's a summary of the information you've provided:

**Contact Information:**
Name: {data.get('first_name')} {data.get('last_name')}
Email: {data.get('email')}
Phone: {data.get('phone')} {('ext. ' + data.get('extension')) if data.get('extension') and data.get('extension') != 'None' else ''}
Phone Type: {data.get('phone_type', 'Not specified')}
{('Routing Instructions: ' + data.get('routing')) if data.get('routing') and data.get('routing') != 'N/A - Direct line' else ''}

**Company Information:**
Company: {data.get('company')}
Website: {data.get('url')}

**Position Details:**
Position: {data.get('position')}
Job Type: {data.get('job_type')}
Location: {data.get('location')}
Compensation: {data.get('pay_type')} - ${data.get('pay_amount')}

**Job Description:**
{data.get('job_description', 'Not provided')}

Does everything look correct?
"""

@app.route('/api/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        user_message = data.get('message', '').strip()
        session_id = get_session_id(request)
        
        # Initialize session if not exists
        if session_id not in user_sessions:
            user_sessions[session_id] = {
                'state': STATES['IDLE'],
                'data': {},
                'captcha_attempts': 0
            }
        
        user_session = user_sessions[session_id]
        current_state = user_session['state']
        session_data = user_session['data']
        
        response_text = ""
        
        # Check if user wants to connect (trigger the flow)
        if current_state == STATES['IDLE']:
            if any(keyword in user_message.lower() for keyword in CONNECTION_KEYWORDS):
                user_session['state'] = STATES['AWAITING_NAME']
                response_text = "I'd be glad to get you connected! First, let me capture your first and last name."
            else:
                # Use Groq for general questions
                system_context = f"""You are an AI assistant for Wayne Martin Jr's portfolio.
                
Wayne is a Blue Diamond Technical Expert at Kaseya with 4+ years in Technical Support and Cloud Engineering.
Skills: SQL, DBeaver, Microsoft 365, OpenSearch, Grafana, Python, Oracle Cloud Infrastructure

Contact: iamreadyto@hirewaynemartinjr.com
GitHub: github.com/waynemartinjr
Schedule: calendly.com/hirewaynemartinjr
Availability: Monday-Friday, 2:45pm-5:30pm EST

Keep responses helpful and professional."""
                
                completion = groq_client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[
                        {"role": "system", "content": system_context},
                        {"role": "user", "content": user_message}
                    ],
                    temperature=0.7,
                    max_tokens=300
                )
                response_text = completion.choices[0].message.content
        
        # AWAITING_NAME state
        elif current_state == STATES['AWAITING_NAME']:
            # Check if input is only numbers or contains no letters
            if user_message.isdigit() or not any(c.isalpha() for c in user_message):
                response_text = "Please be sure to type your responses accurately so we can provide the correct information to Wayne. I need your first and last name (e.g., John Smith)."
            # Check for invalid patterns
            elif user_message.lower().startswith('the '):
                response_text = "Please provide your actual first and last name, not a nickname or stage name (e.g., John Smith, not 'The Rock')."
            else:
                name_parts = user_message.split()
                if len(name_parts) < 2:
                    response_text = "Please provide both your first and last name (e.g., John Smith)."
                # Check that both first and last name have at least 2 characters
                elif len(name_parts[0]) < 2 or len(name_parts[1]) < 2:
                    response_text = "Please provide a valid first and last name. Both names should be at least 2 characters long."
                # Check for numbers in name
                elif any(char.isdigit() for char in user_message):
                    response_text = "Names should not contain numbers. Please provide a valid first and last name."
                else:
                    session_data['first_name'] = name_parts[0]
                    session_data['last_name'] = ' '.join(name_parts[1:])
                    user_session['state'] = STATES['AWAITING_EMAIL']
                    response_text = f"Happy to meet you, {session_data['first_name']}! Now, may I have your email address?"
        
        # AWAITING_EMAIL state
        elif current_state == STATES['AWAITING_EMAIL']:
            if validate_email(user_message):
                session_data['email'] = user_message
                user_session['state'] = STATES['VERIFYING_EMAIL']
                response_text = f"Great! Just to confirm, is this email correct?\n\n{user_message}"
            else:
                response_text = "That doesn't look like a valid email address. Please provide a valid email (e.g., name@company.com)."
        
        # VERIFYING_EMAIL state
        elif current_state == STATES['VERIFYING_EMAIL']:
            if 'yes' in user_message.lower() or 'correct' in user_message.lower():
                user_session['state'] = STATES['AWAITING_PHONE']
                response_text = f"Alright, cool! Thank you for confirming, {session_data['first_name']}. Now, what's your best contact phone number? (Format: xxx-xxx-xxxx or 1-xxx-xxx-xxxx)"
            elif 'no' in user_message.lower():
                user_session['state'] = STATES['AWAITING_EMAIL']
                response_text = "Alright, let's get this patched up. Please provide your corrected email address."
            else:
                response_text = f"Please respond with 'yes' if {session_data['email']} is correct, or 'no' if you need to fix it."
        
        # AWAITING_PHONE state
        elif current_state == STATES['AWAITING_PHONE']:
            if validate_phone(user_message):
                session_data['phone'] = user_message
                user_session['state'] = STATES['VERIFYING_PHONE']
                response_text = f"Got it! Let me verify - is this phone number correct?\n\n{user_message}"
            else:
                response_text = "Please provide your phone number in this format: xxx-xxx-xxxx or 1-xxx-xxx-xxxx"
        
        # VERIFYING_PHONE state
        elif current_state == STATES['VERIFYING_PHONE']:
            if 'yes' in user_message.lower() or 'correct' in user_message.lower():
                # If in correction mode, skip extension/direct line questions and go back to review
                if 'in_correction' in user_session and user_session['in_correction']:
                    user_session['in_correction'] = False
                    user_session['state'] = STATES['AWAITING_FINAL_REVIEW']
                    response_text = "Phone number updated! Let me show you the updated summary:\n\n" + format_summary(session_data)
                else:
                    user_session['state'] = STATES['AWAITING_EXTENSION']
                    response_text = "Perfect! Do you have an extension number? (Type the extension number, or 'no' if you don't have one)"
            elif 'no' in user_message.lower():
                user_session['state'] = STATES['AWAITING_PHONE']
                response_text = "Let's be sure we have your correct contact information. Please provide your phone number again (Format: xxx-xxx-xxxx or 1-xxx-xxx-xxxx)."
            else:
                response_text = f"Please respond with 'yes' if {session_data['phone']} is correct, or 'no' to fix it."
        
        
        # AWAITING_EXTENSION state
        elif current_state == STATES['AWAITING_EXTENSION']:
            if 'no' in user_message.lower() or 'none' in user_message.lower():
                session_data['extension'] = 'None'
                # No extension = ask if direct or general
                user_session['state'] = STATES['AWAITING_DIRECT_LINE']
                response_text = "No problem! Is this phone number a direct line to you, or a general company line?"
            elif user_message.isdigit():
                session_data['extension'] = user_message
                # Extension provided = automatically direct line, skip the question
                session_data['phone_type'] = 'Direct line (extension provided)'
                user_session['state'] = STATES['AWAITING_COMPANY']
                response_text = f"Got it, extension {user_message}. What's your company or business name?"
            else:
                response_text = "Please enter your extension number (digits only), or type 'no' if you don't have one."
                
        # AWAITING_DIRECT_LINE state
        elif current_state == STATES['AWAITING_DIRECT_LINE']:
            if 'direct' in user_message.lower():
                session_data['phone_type'] = 'Direct line'
                session_data['routing'] = 'N/A - Direct line'
                user_session['state'] = STATES['AWAITING_COMPANY']
                response_text = "Perfect! What's your company or business name?"
            elif 'general' in user_message.lower() or 'company' in user_message.lower():
                session_data['phone_type'] = 'General company line'
                user_session['state'] = STATES['AWAITING_ROUTING']
                response_text = "Got it! To help Wayne reach you, please provide the routing instructions. What numbers or options should be pressed to reach you or the recruitment/hiring department? (e.g., 'Press 2 for HR, then extension 44' or 'Press 0 for operator, ask for John in Recruiting')"
            else:
                response_text = "Please specify: is this a 'direct line' to you, or a 'general company line'?"
                
        # AWAITING_ROUTING state
        elif current_state == STATES['AWAITING_ROUTING']:
            if len(user_message.strip()) < 3:
                response_text = "Please provide clear routing instructions so Wayne can reach you (e.g., 'Press 2 for HR' or 'Ask operator for John')."
            else:
                session_data['routing'] = user_message
                user_session['state'] = STATES['AWAITING_COMPANY']
                response_text = "Thank you! That's very helpful. What's your company or business name?"
                # AWAITING_COMPANY state
        elif current_state == STATES['AWAITING_COMPANY']:
            # Check if input is only numbers or has no letters
            if user_message.isdigit() or not any(c.isalpha() for c in user_message):
                response_text = "Please be sure to type your responses accurately. I need a valid company or business name (e.g., Microsoft, ABC Consulting Group, TechCorp Inc.)."
            elif len(user_message) < 2:
                response_text = "Please provide a complete company name."
            else:
                session_data['company'] = user_message
                user_session['state'] = STATES['VERIFYING_COMPANY']
                response_text = f"Just to confirm, the company name is: {user_message}\n\nIs this correct?"
        
        
        # VERIFYING_COMPANY state
        elif current_state == STATES['VERIFYING_COMPANY']:
            if 'yes' in user_message.lower() or 'correct' in user_message.lower():
                user_session['state'] = STATES['AWAITING_URL']
                response_text = f"Great! What's {session_data['company']}'s website URL? (Please include https://)"
            elif 'no' in user_message.lower():
                user_session['state'] = STATES['AWAITING_COMPANY']
                response_text = "No problem! Please provide the correct company name:"
            else:
                response_text = f"Please respond with 'yes' if '{session_data['company']}' is correct, or 'no' to fix it."
                # AWAITING_URL state
        elif current_state == STATES['AWAITING_URL']:
            if validate_url(user_message):
                session_data['url'] = user_message
                user_session['state'] = STATES['AWAITING_POSITION']
                response_text = "Thank you! What's the name of the position you're recruiting for?"
            else:
                response_text = "Please provide a valid URL starting with http:// or https:// (e.g., https://company.com)"
        
        # AWAITING_POSITION state
        elif current_state == STATES['AWAITING_POSITION']:
            # Check if input is only numbers or has no letters
            if user_message.isdigit() or not any(c.isalpha() for c in user_message):
                response_text = "Please be sure to type your responses accurately. I need the job title/position name (e.g., Senior Software Engineer, Cloud Architect, etc.)."
            elif len(user_message.split()) < 2:
                response_text = "Please provide a complete position title (e.g., Senior Software Engineer, Technical Support Specialist)."
            else:
                session_data['position'] = user_message
                user_session['state'] = STATES['VERIFYING_POSITION']
                response_text = f"Just to confirm, the position title is: {user_message}\n\nIs this correct?"
        
        
        # VERIFYING_POSITION state
        elif current_state == STATES['VERIFYING_POSITION']:
            if 'yes' in user_message.lower() or 'correct' in user_message.lower():
                user_session['state'] = STATES['AWAITING_JOB_TYPE']
                response_text = "Okay! Is this a full-time, part-time, or contract position?"
            elif 'no' in user_message.lower():
                user_session['state'] = STATES['AWAITING_POSITION']
                response_text = "No problem! Please provide the correct position title:"
            else:
                response_text = f"Please respond with 'yes' if '{session_data['position']}' is correct, or 'no' to fix it."
                # AWAITING_JOB_TYPE state
        elif current_state == STATES['AWAITING_JOB_TYPE']:
            job_type = user_message.lower()
            if 'full' in job_type or 'full-time' in job_type:
                session_data['job_type'] = 'Full-time'
                # Check if we're in correction mode
                if 'in_correction' in user_session and user_session['in_correction']:
                    user_session['in_correction'] = False
                    user_session['state'] = STATES['AWAITING_FINAL_REVIEW']
                    response_text = "Got it! Updated to Full-time. Let me show you the updated summary:\n\n" + format_summary(session_data)
                else:
                    user_session['state'] = STATES['AWAITING_LOCATION']
                    response_text = "Thank you! Is this an in-office, remote, or hybrid position?"
            elif 'part' in job_type or 'part-time' in job_type:
                session_data['job_type'] = 'Part-time'
                if 'in_correction' in user_session and user_session['in_correction']:
                    user_session['in_correction'] = False
                    user_session['state'] = STATES['AWAITING_FINAL_REVIEW']
                    response_text = "Got it! Updated to Part-time. Let me show you the updated summary:\n\n" + format_summary(session_data)
                else:
                    user_session['state'] = STATES['AWAITING_LOCATION']
                    response_text = "Thank you! Is this an in-office, remote, or hybrid position?"
            elif 'contract' in job_type:
                session_data['job_type'] = 'Contract'
                if 'in_correction' in user_session and user_session['in_correction']:
                    user_session['in_correction'] = False
                    user_session['state'] = STATES['AWAITING_FINAL_REVIEW']
                    response_text = "Got it! Updated to Contract. Let me show you the updated summary:\n\n" + format_summary(session_data)
                else:
                    user_session['state'] = STATES['AWAITING_LOCATION']
                    response_text = "Thank you! Is this an in-office, remote, or hybrid position?"
            else:
                response_text = "I'm sorry, that response is not accepted. Please specify: full-time, part-time, or contract."
        
        # AWAITING_LOCATION state  
        elif current_state == STATES['AWAITING_LOCATION']:
            location = user_message.lower()
            if 'office' in location or 'in-office' in location:
                session_data['location'] = 'In-office'
                if 'in_correction' in user_session and user_session['in_correction']:
                    user_session['in_correction'] = False
                    user_session['state'] = STATES['AWAITING_FINAL_REVIEW']
                    response_text = "Got it! Updated to In-office. Let me show you the updated summary:\n\n" + format_summary(session_data)
                else:
                    user_session['state'] = STATES['AWAITING_JD_QUESTION']
                    response_text = "Thank you! Do you have a copy and paste job description for Wayne to review prior to the scheduled call? (Yes or No)"
            elif 'remote' in location:
                session_data['location'] = 'Remote'
                if 'in_correction' in user_session and user_session['in_correction']:
                    user_session['in_correction'] = False
                    user_session['state'] = STATES['AWAITING_FINAL_REVIEW']
                    response_text = "Got it! Updated to Remote. Let me show you the updated summary:\n\n" + format_summary(session_data)
                else:
                    user_session['state'] = STATES['AWAITING_JD_QUESTION']
                    response_text = "Thank you! Do you have a copy and paste job description for Wayne to review prior to the scheduled call? (Yes or No)"
            elif 'hybrid' in location:
                session_data['location'] = 'Hybrid'
                if 'in_correction' in user_session and user_session['in_correction']:
                    user_session['in_correction'] = False
                    user_session['state'] = STATES['AWAITING_FINAL_REVIEW']
                    response_text = "Got it! Updated to Hybrid. Let me show you the updated summary:\n\n" + format_summary(session_data)
                else:
                    user_session['state'] = STATES['AWAITING_JD_QUESTION']
                    response_text = "Thank you! Do you have a copy and paste job description for Wayne to review prior to the scheduled call? (Yes or No)"
            else:
                response_text = "Please be sure to answer our question thoroughly. Is this position: in-office, remote, or hybrid?"
        
        # AWAITING_JD_QUESTION state
        elif current_state == STATES['AWAITING_JD_QUESTION']:
            if 'yes' in user_message.lower():
                user_session['state'] = STATES['AWAITING_JD_TEXT']
                response_text = "Great! Please copy and paste the job description below:"
            elif 'no' in user_message.lower():
                session_data['job_description'] = 'Not provided'
                user_session['state'] = STATES['AWAITING_PAY_TYPE']
                response_text = "Ah shucks! I'll inform Wayne that a job description is not available at this time. Now, is this an hourly or salary opportunity?"
            else:
                response_text = "Please respond with 'yes' or 'no'."
        
        # AWAITING_JD_TEXT state
        elif current_state == STATES['AWAITING_JD_TEXT']:
            session_data['job_description'] = user_message
            user_session['state'] = STATES['AWAITING_PAY_TYPE']
            response_text = "Thank you! Is this an hourly or salary opportunity?"
        
        # AWAITING_PAY_TYPE state
        elif current_state == STATES['AWAITING_PAY_TYPE']:
            pay_type = user_message.lower()
            if 'hour' in pay_type:
                session_data['pay_type'] = 'Hourly'
                user_session['state'] = STATES['AWAITING_PAY_AMOUNT']
                response_text = "Alright, time to show me the money! How much per hour will Wayne get paid? (Enter amount without $ sign)"
            elif 'salary' in pay_type:
                session_data['pay_type'] = 'Salary'
                user_session['state'] = STATES['AWAITING_PAY_AMOUNT']
                response_text = "Alright, time to show me the money! What's the annual salary? (Enter amount without $ sign)"
            elif 'no' in pay_type:
                response_text = "Alrighty, what type of paid opportunity is this?"
            else:
                response_text = "Please specify: hourly or salary."
        
        # AWAITING_PAY_AMOUNT state
        elif current_state == STATES['AWAITING_PAY_AMOUNT']:
            # Remove $ and commas
            amount = user_message.replace('$', '').replace(',', '').strip()
            if '.' in amount:
                response_text = "Sorry, we don't accept cents but we accept dollars. Please re-enter your value to the nearest dollar."
            elif amount.isdigit():
                session_data['pay_amount'] = amount
                user_session['state'] = STATES['AWAITING_FINAL_REVIEW']
                response_text = format_summary(session_data)
            else:
                response_text = "Please enter a valid numeric amount (whole dollars only, no cents)."
        
        # AWAITING_FINAL_REVIEW state
        elif current_state == STATES['AWAITING_FINAL_REVIEW']:
            if 'yes' in user_message.lower() or 'correct' in user_message.lower() or 'good' in user_message.lower():
                # Send alert email
                send_recruitment_alert(session_data)
                
                # Move to complete
                user_session['state'] = STATES['COMPLETE']
                response_text = f"Thank you, {session_data['first_name']} {session_data['last_name']}, for taking the time to fill out this wonderful opportunity! I will be sure to notify Wayne of this opportunity and he will be ready to meet with you.\n\nYou can schedule a time with Wayne here: {os.getenv('CALENDLY_LINK')}\n\nIs there anything else I can help you with?"
            elif 'no' in user_message.lower():
                user_session['state'] = STATES['AWAITING_CORRECTIONS']
                response_text = "Alright, what do we need to adjust? (Options: name, email, phone, company, url, position, job type, location, job description, pay type, pay amount)"
            else:
                response_text = "Please respond with 'yes' if everything looks correct, or 'no' if you need to make changes."
        
        # AWAITING_CORRECTIONS state
        elif current_state == STATES['AWAITING_CORRECTIONS']:
            correction = user_message.lower()
            # Set correction flag
            user_session['in_correction'] = True
            
            if 'phone' in correction:
                user_session['state'] = STATES['AWAITING_PHONE']
                response_text = "Alright, let's change the phone number. Please provide the correct phone number (Format: xxx-xxx-xxxx):"
            elif 'email' in correction:
                user_session['state'] = STATES['AWAITING_EMAIL']
                response_text = "Alright, let's change the email address. Please provide the correct email:"
            elif 'url' in correction or 'website' in correction:
                user_session['state'] = STATES['AWAITING_URL']
                response_text = "Alright, let's get that URL adjusted. Please provide the correct website URL:"
            elif 'location' in correction or 'office' in correction or 'remote' in correction or 'hybrid' in correction:
                user_session['state'] = STATES['AWAITING_LOCATION']
                response_text = "Okay, let's change the location of this job. Is it: in-office, remote, or hybrid?"
            elif 'pay' in correction or 'salary' in correction or 'wage' in correction or 'compensation' in correction:
                user_session['state'] = STATES['AWAITING_PAY_TYPE']
                response_text = "Okay, let's update the compensation. Is this an hourly or salary opportunity?"
            elif 'position' in correction or 'title' in correction:
                user_session['state'] = STATES['AWAITING_POSITION']
                response_text = "Alright, what's the correct position title?"
            elif 'job type' in correction or 'full' in correction or 'part' in correction or 'contract' in correction:
                user_session['state'] = STATES['AWAITING_JOB_TYPE']
                response_text = "Got it. Is this a full-time, part-time, or contract position?"
            elif 'company' in correction or 'business' in correction:
                user_session['state'] = STATES['AWAITING_COMPANY']
                response_text = "Alright, let's update the company name. What's the correct company name?"
            elif 'name' in correction:
                user_session['state'] = STATES['AWAITING_NAME']
                response_text = "Alright, let's update your name. Please provide your first and last name:"
            else:
                response_text = "Please specify which field needs to be corrected: name, email, phone, company, url, position, job type, location, pay type, or pay amount."
        
        # COMPLETE state
        elif current_state == STATES['COMPLETE']:
            if 'no' in user_message.lower():
                response_text = "Take care!"
                # Reset session
                del user_sessions[session_id]
            else:
                # Use Groq for follow-up questions
                system_context = f"""You are an AI assistant for Wayne Martin Jr's portfolio.
Keep responses brief and helpful. If they ask to connect again, remind them they've already submitted their information."""
                
                completion = groq_client.chat.completions.create(
                    model="llama-3.3-70b-versatile",
                    messages=[
                        {"role": "system", "content": system_context},
                        {"role": "user", "content": user_message}
                    ],
                    temperature=0.7,
                    max_tokens=200
                )
                response_text = completion.choices[0].message.content
        
        return jsonify({
            'response': response_text,
            'session_id': session_id,
            'state': current_state
        })
        
    except Exception as e:
        print(f"Error: {str(e)}")
        return jsonify({
            'response': 'Sorry, I encountered an error. Please try again or email iamreadyto@hirewaynemartinjr.com directly.',
            'error': str(e)
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
