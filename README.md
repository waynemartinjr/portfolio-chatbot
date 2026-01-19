# Portfolio Recruitment Chatbot

An intelligent AI-powered chatbot that screens job recruiters through a comprehensive multi-step conversation flow, capturing all relevant job details before scheduling a call.

## 🎯 Features

- **20+ Conversation States** - Smart state machine handling complex recruitment workflows
- **Input Validation** - Phone numbers, emails, URLs, company names, position titles
- **AI-Powered Responses** - Groq LLaMA 3.3 70B for natural conversations
- **Email Alerts** - SendGrid integration for detailed recruitment notifications
- **SMS Alerts** - Twilio integration for instant mobile notifications
- **Correction Flow** - Allows recruiters to review and fix any information
- **Session Management** - Persistent conversation state across messages
- **Professional Error Handling** - Context-aware validation and re-prompting

## 📋 What It Collects

The chatbot systematically gathers:

1. **Recruiter Information**
   - Full name
   - Email address (validated)
   - Phone number with extension (validated: xxx-xxx-xxxx or 1-xxx-xxx-xxxx)
   - Direct line vs general company line
   - Routing instructions (if general line)

2. **Company Details**
   - Company name
   - Company website URL (validated)

3. **Position Information**
   - Position title
   - Job type (Full-time, Part-time, Contract)
   - Location (In-office, Remote, Hybrid)
   - Job description (optional)
   - Compensation type (Hourly vs Salary)
   - Compensation amount

4. **Final Review**
   - Complete summary for verification
   - Field-specific corrections
   - Email + SMS alert upon approval

## 🛠️ Tech Stack

- **Backend:** Python 3.8, Flask
- **AI:** Groq API (LLaMA 3.3 70B)
- **Email:** SendGrid API
- **SMS:** Twilio API
- **Deployment:** Ubuntu Server, Nginx, Gunicorn, Systemd
- **Session Management:** In-memory with secure session IDs

## 🚀 Installation

### Prerequisites
```bash
# Ubuntu/Debian
sudo apt update
sudo apt install python3 python3-pip nginx
```

### Setup
```bash
# Clone the repository
git clone https://github.com/waynemartinjr/portfolio-chatbot.git
cd portfolio-chatbot

# Install dependencies
pip3 install -r requirements.txt

# Create .env file
cp .env.example .env
# Edit .env with your actual API keys
nano .env

# Run locally
python3 app.py
```

## 🔧 Configuration

Create a `.env` file with:
```env
GROQ_API_KEY=your_groq_api_key
SENDGRID_API_KEY=your_sendgrid_api_key
TWILIO_ACCOUNT_SID=your_twilio_sid
TWILIO_AUTH_TOKEN=your_twilio_token
TWILIO_FROM_NUMBER=+1234567890
ALERT_EMAIL=your_email@example.com
ALERT_PHONE_NUMBER=+1234567890
CALENDLY_LINK=https://calendly.com/your_username
ZOOM_LINK=your_zoom_link
```

## 🌐 Deployment

### Systemd Service
```bash
sudo nano /etc/systemd/system/portfolio-chatbot.service
```
```ini
[Unit]
Description=Portfolio Chatbot API
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu/portfolio-chatbot
Environment="PATH=/home/ubuntu/.local/bin:/usr/bin"
ExecStart=/home/ubuntu/.local/bin/gunicorn --bind 127.0.0.1:5000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```
```bash
sudo systemctl enable portfolio-chatbot
sudo systemctl start portfolio-chatbot
```

### Nginx Configuration
```nginx
location /api/chat {
    proxy_pass http://127.0.0.1:5000/api/chat;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
}
```

## 📊 Conversation Flow
```
User: "I want to connect with Wayne"
Bot: "I'd be glad to get you connected! First, let me capture your first and last name."

→ Name Collection & Validation
→ Email Collection & Verification
→ Phone Collection & Verification
→ Extension Question
→ Direct Line vs General Line
→ Routing Instructions (if general)
→ Company Name & Verification
→ Company URL Validation
→ Position Title & Verification
→ Job Type (Full-time/Part-time/Contract)
→ Location (In-office/Remote/Hybrid)
→ Job Description (Optional)
→ Pay Type (Hourly/Salary)
→ Pay Amount
→ Summary Review
→ Corrections Loop
→ Final Submission
→ Email + SMS Alerts Sent
→ Calendly Link Provided
```

## 🧪 Testing

Test the chatbot by sending a POST request:
```bash
curl -X POST http://localhost:5000/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "I want to connect with Wayne"}'
```

## 🎯 Use Cases

- Portfolio websites for job seekers
- Recruitment screening automation
- Contact form replacement with intelligence
- Lead qualification for consultants
- Event registration with detailed capture

## 📈 Future Enhancements

- [ ] CAPTCHA verification (3 strikes)
- [ ] Eye chart redirect for failed verification
- [ ] Database persistence (Redis/PostgreSQL)
- [ ] Analytics dashboard
- [ ] Multi-language support
- [ ] Voice interface integration

## 📝 License

MIT License - feel free to use this for your own portfolio!

## 👤 Author

**Wayne Martin Jr**
- Portfolio: [hirewaynemartinjr.com](https://hirewaynemartinjr.com)
- GitHub: [@waynemartinjr](https://github.com/waynemartinjr)
- Email: iamreadyto@hirewaynemartinjr.com

## 🙏 Acknowledgments

Built with guidance from Claude (Anthropic) during a collaborative coding session.

---

⭐ **If this helped you, consider starring the repo!**
