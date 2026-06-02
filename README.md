# X Actions 🐦

X/Twitter automation toolkit — API-based + browser-based (CDP).

## Features

**API Mode** (`x_auto.py`):
- Like tweets
- Retweet / Quote tweet
- Follow users
- Post tweets
- Multi-account rotation
- Auto-retry on rate limits

**Browser Mode** (`inject.py` + `.js` scripts):
- CDP injection via CloakBrowser
- DOM click-based actions (bypasses API limits)
- Works when API returns 344/226 errors

## Setup

```bash
# 1. Clone
git clone <repo>
cd x-actions

# 2. Install deps
pip install requests python-dotenv

# 3. Configure
cp .env.example .env
# Edit .env with your X cookies

# 4. Run
python3 x_auto.py
```

## Getting X Cookies

1. Open x.com in browser
2. Login → F12 → Application → Cookies → x.com
3. Copy `auth_token` and `ct0` values
4. Paste into `.env`

## API vs Browser

| Feature | API (`x_auto.py`) | Browser (`inject.py`) |
|---|---|---|
| Speed | Fast (~1s) | Slow (~3-5s) |
| Daily limit | 344 actions/day | No limit |
| Anti-bot | Can get 226/344 | Bypasses via DOM |
| Setup | Cookies only | CloakBrowser needed |

**Recommendation**: Use API for speed, switch to browser when hitting limits.

## Files

```
x_auto.py          # Main API automation module
inject.py          # CDP injection helper
login_x.py         # Cookie-based X login via CDP
nav.py             # Navigation helper
follow_user.js     # Follow user action
retweet_tweet.js   # Retweet action
like_tweet.js      # Like action
quote_tweet.js     # Quote tweet action
```

## Usage Examples

```python
from x_auto import get_available_account, like, retweet, follow, post

# Like a tweet
like("2056799898205368350")

# Retweet
retweet("2056799898205368350")

# Follow user (needs user ID, not handle)
follow("2057327940183232512")

# Post tweet
post("Hello from X Actions! 🚀")
```

## Notes

- Cookies expire after ~2 weeks — refresh from browser
- `auth_token` and `ct0` are session-bound
- Don't mix actions across accounts in one session
- Browser mode needs CloakBrowser running with a profile
