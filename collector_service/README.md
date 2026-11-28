# É Pra Você production metrics collector

Minimal first-party, opt-in event collector for the personalized card pilot.

Stored fields: event UUID, server timestamp/day, content, locale, event, source, medium, campaign.
Not stored: IP, user-agent, cookies, name, message, birthday/date, raw URL.

Required environment variables:
- DATABASE_URL
- ALLOWED_ORIGIN=https://idelta775-hash.github.io
- ADMIN_TOKEN

Endpoints:
- GET /health
- POST/OPTIONS /event
- GET /report (Bearer ADMIN_TOKEN)
