#!/usr/bin/env python3
"""
X/Twitter Automation v3 — Single-Account Per Garapan + XActions Fallback
Rule: 1 garapan = 1 akun X. Kalau kena 344/226 → fallback ke XActions (browser DOM click).
Rotate akun CUMA buat garapan berbeda, BUKAN dalam 1 garapan yang sama.
"""

import requests
import re
import json
import time
import os
import sys
import random
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from dotenv import load_dotenv

load_dotenv('.env')

# ===================== MULTI-ACCOUNT SETUP =====================
# Accounts are used for DIFFERENT garapan, NOT for rotation within same task.

ACCOUNTS = [
    {
        'name': 'main',
        'handle': '@ilham1711ilham',
        'auth_token': os.getenv('X_AUTH_TOKEN'),
        'ct0': os.getenv('X_CT0'),
        'limited_until': None,
        'last_post': None,
        'posts_today': 0,
        'warm': False,
    },
    {
        'name': 'x2',
        'handle': '@aripin171104',
        'auth_token': os.getenv('X2_AUTH_TOKEN'),
        'ct0': os.getenv('X2_CT0'),
        'limited_until': None,
        'last_post': None,
        'posts_today': 0,
        'warm': False,
    },
    {
        'name': 'x3',
        'handle': '@aripin171103',
        'auth_token': os.getenv('X3_AUTH_TOKEN'),
        'ct0': os.getenv('X3_CT0'),
        'limited_until': None,
        'last_post': None,
        'posts_today': 0,
        'warm': False,
    },
]

# Filter out accounts with missing creds
ACCOUNTS = [a for a in ACCOUNTS if a['auth_token'] and a['ct0']]

CURRENT_IDX = 0
MIN_DELAY_SECONDS = 150  # 2.5 min between posts per account
MAX_POSTS_PER_ACCOUNT = 25  # stay under 344 daily limit

# GraphQL queryIds
QID = {
    'CreateTweet': 'H-t2v_HvFR07ZBP9aOeKoA',
    'FavoriteTweet': 'lI07N6Otwv1PhnEgXILM7A',
    'UnfavoriteTweet': 'ZYKSe-w7KEslx3JhSIk5LA',
    'CreateRetweet': 'mbRO74GrOvSfRcJnlMapnQ',
    'DeleteRetweet': 'ZyZigVsNiFO6v1dEks1eWg',
    'UserByScreenName': 'IGgvgiOx4QZndDHuD3x9TQ',
    'HomeTimeline': '7zlnp2TxC044W4C1ZUJMHw',
    'SearchTimeline': 'Yw6L66Pw54NHKuq4Dp7b4Q',
}

# MINIMAL features — bloated dict causes 405!
FEATURES = {
    'rweb_tipjar_consumption_enabled': True,
    'responsive_web_graphql_exclude_directive_enabled': True,
    'verified_phone_label_enabled': False,
    'responsive_web_graphql_timeline_navigation_enabled': True,
}

# Aliases for backward compat
FEATURES_TWEET = FEATURES
FEATURES_RETWEET = FEATURES

_BEARER_CACHE = None

# ===================== XACTIONS FALLBACK (CloakBrowser) =====================
# Old VPS 129.226.95.150 — CloakBrowser Docker with XActions scripts
OLD_VPS_HOST = '129.226.95.150'
OLD_VPS_USER = 'root'
OLD_VPS_KEY = '/root/.ssh/old_vps_key'
XACTIONS_SCRIPT = '/data/xactions-scripts/xactions_v2.py'


def _xactions_available():
    """Check if old VPS is reachable."""
    try:
        r = subprocess.run(
            ['ssh', '-i', OLD_VPS_KEY, '-o', 'ConnectTimeout=5', '-o', 'StrictHostKeyChecking=no',
             f'{OLD_VPS_USER}@{OLD_VPS_HOST}', 'echo ok'],
            capture_output=True, text=True, timeout=10
        )
        return r.returncode == 0 and 'ok' in r.stdout
    except:
        return False


def xactions_fallback(action, url, text=None, acc_name='main'):
    """
    Execute X action via CloakBrowser XActions (browser DOM click).
    Uses the SAME account's cookies — no rotation.
    
    Args:
        action: 'like', 'retweet', 'quote', 'follow', 'post'
        url: tweet URL or profile URL
        text: quote text (only for 'quote' and 'post' actions)
        acc_name: account name to use ('main', 'x2', 'x3')
    
    Returns:
        dict with 'ok' or 'error'
    """
    # Get account by name
    acc = next((a for a in ACCOUNTS if a['name'] == acc_name), ACCOUNTS[0])
    
    _log(f"🌐 XActions fallback: {action} via {acc['handle']} (browser DOM)")
    
    # Step 1: Login with account cookies
    login_cmd = [
        'ssh', '-i', OLD_VPS_KEY, '-o', 'StrictHostKeyChecking=no',
        f'{OLD_VPS_USER}@{OLD_VPS_HOST}',
        f'sudo docker exec cloakbrowser python3 /data/xactions-scripts/login_x.py '
        f'--auth-token "{acc["auth_token"]}" --ct0 "{acc["ct0"]}"'
    ]
    
    try:
        r = subprocess.run(login_cmd, capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            return {'error': f'xactions_login_failed: {r.stderr[:200]}'}
    except subprocess.TimeoutExpired:
        return {'error': 'xactions_login_timeout'}
    
    # Step 2: Execute action
    cmd_parts = [
        'ssh', '-i', OLD_VPS_KEY, '-o', 'StrictHostKeyChecking=no',
        f'{OLD_VPS_USER}@{OLD_VPS_HOST}',
        f'sudo docker exec cloakbrowser python3 {XACTIONS_SCRIPT} {action} "{url}"'
    ]
    if text:
        # Escape quotes in text
        safe_text = text.replace('"', '\\"').replace("'", "\\'")
        cmd_parts[-1] += f' "{safe_text}"'
    
    try:
        r = subprocess.run(cmd_parts, capture_output=True, text=True, timeout=60)
        output = r.stdout.strip()
        
        if r.returncode != 0:
            return {'error': f'xactions_exec_failed: {r.stderr[:200]}'}
        
        # Parse result
        if 'SUCCESS' in output or 'OK' in output or 'success' in output.lower():
            _log(f"✅ XActions {action} success via {acc['handle']}")
            return {'ok': True, 'method': 'xactions', 'account': acc['handle'], 'output': output}
        elif 'ALREADY' in output:
            _log(f"ℹ️ XActions {action} already done via {acc['handle']}")
            return {'ok': True, 'method': 'xactions', 'account': acc['handle'], 'already': True, 'output': output}
        else:
            return {'error': f'xactions_unknown: {output[:200]}', 'account': acc['handle']}
    
    except subprocess.TimeoutExpired:
        return {'error': 'xactions_timeout', 'account': acc['handle']}


# ===================== HELPERS =====================

def _log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}]", msg, flush=True)


def get_bearer():
    global _BEARER_CACHE
    if _BEARER_CACHE:
        return _BEARER_CACHE
    try:
        r = requests.get('https://x.com', headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
        scripts = re.findall(r'src="(https://abs\.twimg\.com/responsive-web/client-web[^"]+\.js)"', r.text)
        for url in scripts[:5]:
            r2 = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=10)
            m = re.search(r'Bearer ([A-Za-z0-9%_=/+]+)', r2.text)
            if m:
                _BEARER_CACHE = m.group(1)
                return _BEARER_CACHE
    except:
        pass
    _BEARER_CACHE = 'AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs%3D1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA'
    return _BEARER_CACHE


def _headers(acc):
    return {
        'authorization': f'Bearer {get_bearer()}',
        'x-csrf-token': acc['ct0'],
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'x-twitter-active-user': 'yes',
        'x-twitter-client-language': 'en',
        'cookie': f"auth_token={acc['auth_token']}; ct0={acc['ct0']}"
    }


# ===================== ACCOUNT SELECTION (per garapan) =====================

def get_available_account():
    """
    Get next available account for a NEW garapan.
    NOTE: This is for picking which account to use for a task,
    NOT for rotating within the same task when rate-limited.
    """
    global CURRENT_IDX
    now = datetime.now()

    for i in range(len(ACCOUNTS)):
        idx = (CURRENT_IDX + i) % len(ACCOUNTS)
        acc = ACCOUNTS[idx]

        # Skip if rate-limited
        if acc['limited_until'] and now < acc['limited_until']:
            _log(f"⏭ {acc['handle']} limited until {acc['limited_until'].strftime('%H:%M')}")
            continue

        # Skip if too soon since last post
        if acc['last_post']:
            elapsed = (now - acc['last_post']).total_seconds()
            if elapsed < MIN_DELAY_SECONDS:
                wait = MIN_DELAY_SECONDS - elapsed
                _log(f"⏳ {acc['handle']} waiting {wait:.0f}s")
                continue

        # Skip if hit daily soft limit
        if acc['posts_today'] >= MAX_POSTS_PER_ACCOUNT:
            _log(f"⏭ {acc['handle']} hit {MAX_POSTS_PER_ACCOUNT} posts today")
            acc['limited_until'] = now + timedelta(hours=4)
            continue

        CURRENT_IDX = (idx + 1) % len(ACCOUNTS)
        return acc

    # All limited — find soonest reset
    soonest = min(
        (a['limited_until'] for a in ACCOUNTS if a['limited_until']),
        default=None
    )
    if soonest:
        wait = (soonest - now).total_seconds()
        if wait > 0:
            _log(f"⏳ All accounts limited. Waiting {wait:.0f}s for soonest reset...")
            time.sleep(min(wait + 5, 300))
            return get_available_account()

    # Fallback: use account with oldest last_post
    acc = min(ACCOUNTS, key=lambda a: a['last_post'] or datetime.min)
    return acc


def get_account_by_name(name):
    """Get specific account by name ('main', 'x2', 'x3')."""
    return next((a for a in ACCOUNTS if a['name'] == name), ACCOUNTS[0])


def mark_success(acc):
    """Mark successful post."""
    acc['last_post'] = datetime.now()
    acc['posts_today'] += 1
    acc['warm'] = True
    _log(f"✅ {acc['handle']} post #{acc['posts_today']} OK")


def mark_limited(acc, hours=2):
    """Mark account as rate-limited."""
    acc['limited_until'] = datetime.now() + timedelta(hours=hours)
    _log(f"🚫 {acc['handle']} limited for {hours}h")


def status():
    """Print status of all accounts."""
    for acc in ACCOUNTS:
        lim = acc['limited_until'].strftime('%H:%M') if acc['limited_until'] else 'OK'
        last = acc['last_post'].strftime('%H:%M:%S') if acc['last_post'] else 'never'
        print(f"  {acc['handle']}: posts={acc['posts_today']}, limited={lim}, last={last}")


# ===================== API CALLS =====================

def _api_post(acc, endpoint, payload):
    """Make API call. Returns result — NO auto-rotation."""
    r = requests.post(
        f'https://x.com/i/api/graphql/{endpoint}',
        headers={**_headers(acc), 'content-type': 'application/json'},
        data=json.dumps(payload),
        timeout=15
    )

    if r.status_code == 200:
        data = r.json()
        errors = data.get('errors', [])
        if errors:
            code = errors[0].get('code', 0)
            msg = errors[0].get('message', '')
            if code == 344:
                mark_limited(acc, hours=2)
                return {'error': 'rate_limited', 'code': 344, 'account': acc['handle']}
            return {'error': msg, 'code': code, 'account': acc['handle']}
        return {'ok': True, 'data': data, 'account': acc['handle']}

    if r.status_code == 429:
        mark_limited(acc, hours=1)
        return {'error': 'rate_limited_429', 'account': acc['handle']}

    if r.status_code in (226, 403):
        return {'error': 'anti_automation', 'code': r.status_code, 'account': acc['handle']}

    return {'error': r.status_code, 'msg': r.text[:300], 'account': acc['handle']}


# ===================== READ ACTIONS =====================

def user_lookup(username):
    """Look up user by screen name."""
    acc = ACCOUNTS[0]
    username = username.lstrip('@')
    r = requests.get(
        f'https://x.com/i/api/graphql/{QID["UserByScreenName"]}/UserByScreenName',
        params={
            'variables': json.dumps({"screen_name": username, "withSafetyModeUserFields": True}),
            'features': json.dumps({"hidden_reply_subscriptions_enabled": True, "responsive_web_graphql_exclude_directive_enabled": True, "verified_phone_label_enabled": False, "responsive_web_graphql_timeline_navigation_enabled": True})
        },
        headers=_headers(acc)
    )
    if r.status_code == 200 and r.text:
        data = r.json()
        user = data.get('data', {}).get('user', {}).get('result', {}).get('legacy', {})
        rest_id = data.get('data', {}).get('user', {}).get('result', {}).get('rest_id', '')
        return {'ok': True, 'id': rest_id, 'name': user.get('name'), 'screen_name': user.get('screen_name'),
                'followers': user.get('followers_count'), 'following': user.get('friends_count'),
                'statuses': user.get('statuses_count'), 'description': user.get('description', '')[:100]}
    return {'error': r.status_code, 'msg': r.text[:200]}


# ===================== WRITE ACTIONS (NO rotation — same account + XActions fallback) =====================

def like(tweet_id, acc=None):
    """Like a tweet. NO rotation — same account."""
    if not acc:
        acc = ACCOUNTS[0]
    r = requests.post(
        f'https://x.com/i/api/graphql/{QID["FavoriteTweet"]}/FavoriteTweet',
        headers={**_headers(acc), 'content-type': 'application/json'},
        data=json.dumps({'variables': {'tweet_id': str(tweet_id)}})
    )
    if r.status_code == 200:
        data = r.json()
        if not data.get('errors'):
            return {'ok': True, 'id': tweet_id, 'account': acc['handle']}
        code = data['errors'][0].get('code', 0)
        if code == 344:
            mark_limited(acc)
        # XActions fallback on 344 or API errors
        if code in (344, 226):
            tweet_url = f"https://x.com/i/status/{tweet_id}"
            return xactions_fallback('like', tweet_url, acc_name=acc['name'])
        return {'error': data['errors'][0].get('message', ''), 'code': code, 'account': acc['handle']}
    # Non-200: fallback on 404/405 (auth expired) too
    if r.status_code in (344, 226, 404, 405):
        _log(f"⚠️ {acc['handle']} like API failed ({r.status_code}), falling back to XActions...")
        tweet_url = f"https://x.com/i/status/{tweet_id}"
        return xactions_fallback('like', tweet_url, acc_name=acc['name'])
    return {'error': r.status_code, 'msg': r.text[:300], 'account': acc['handle']}


def retweet(tweet_id, acc=None):
    """Retweet. On 344/226 → XActions fallback (same account)."""
    if not acc:
        acc = ACCOUNTS[0]
    
    result = _api_post(acc, QID['CreateRetweet'], {
        'variables': {'tweet_id': str(tweet_id), 'dark_request': False},
        'features': FEATURES_RETWEET
    })
    
    if result.get('ok'):
        mark_success(acc)
        return result
    
    # On 344/226/404/405 → XActions fallback (same account!)
    if result.get('code') in (344, 226) or result.get('error') in ('rate_limited', 'anti_automation', 'rate_limited_429') or result.get('error') in (344, 226, 404, 405):
        _log(f"⚠️ {acc['handle']} RT API failed ({result.get('code', result.get('error'))}), falling back to XActions...")
        tweet_url = f"https://x.com/i/status/{tweet_id}"
        return xactions_fallback('retweet', tweet_url, acc_name=acc['name'])
    
    return result


def post(text, acc=None, use_xactions=True):
    """
    Post a tweet. NO rotation — same account.
    On 344/226 → XActions fallback (same account).
    """
    if not acc:
        acc = ACCOUNTS[0]

    # Warm-up: if account hasn't posted yet, post a short warm-up first
    if not acc['warm']:
        _log(f"🔥 Warming up {acc['handle']}...")
        warmup_texts = [
            "gm ☀️", "wagmi 🤝", "building in silence 🔨",
            "on-chain vibes today", "web3 never sleeps 💤",
            "bullish on builders 📈", "early bird gets the airdrop 🐦",
        ]
        warmup = random.choice(warmup_texts)
        r = _api_post(acc, QID['CreateTweet'], {
            'variables': {'tweet_text': warmup, 'dark_request': False},
            'features': FEATURES_TWEET
        })
        if r.get('ok'):
            _log(f"🔥 Warm-up posted: {warmup}")
            acc['warm'] = True
            time.sleep(random.randint(30, 60))

    result = _api_post(acc, QID['CreateTweet'], {
        'variables': {'tweet_text': text, 'dark_request': False},
        'features': FEATURES_TWEET
    })
    
    if result.get('ok'):
        tid = result['data'].get('data', {}).get('create_tweet', {}).get('tweet_results', {}).get('result', {}).get('rest_id')
        mark_success(acc)
        return {'ok': True, 'tweet_id': tid, 'account': acc['handle']}
    
    # On 344/226/404/405 → XActions fallback (same account!)
    if use_xactions and (result.get('code') in (344, 226) or result.get('error') in (344, 226, 404, 405)):
        _log(f"⚠️ {acc['handle']} post API failed ({result.get('code', result.get('error'))}), falling back to XActions...")
        return xactions_fallback('post', None, text=text, acc_name=acc['name'])
    
    return result


def quote_tweet(tweet_id, text, acc=None, use_xactions=True):
    """
    Quote tweet. NO rotation — same account.
    On 344/226 → XActions fallback (same account).
    """
    if not acc:
        acc = ACCOUNTS[0]

    # Warm-up
    if not acc['warm']:
        _log(f"🔥 Warming up {acc['handle']}...")
        warmup = random.choice(["gm ☀️", "wagmi 🤝", "on-chain vibes 📊"])
        r = _api_post(acc, QID['CreateTweet'], {
            'variables': {'tweet_text': warmup, 'dark_request': False},
            'features': FEATURES_TWEET
        })
        if r.get('ok'):
            acc['warm'] = True
            time.sleep(random.randint(30, 60))

    result = _api_post(acc, QID['CreateTweet'], {
        'variables': {
            'tweet_text': text,
            'attachment_url': f'https://x.com/i/status/{tweet_id}',
            'dark_request': False
        },
        'features': FEATURES_TWEET
    })
    
    if result.get('ok'):
        tid = result['data'].get('data', {}).get('create_tweet', {}).get('tweet_results', {}).get('result', {}).get('rest_id')
        mark_success(acc)
        return {'ok': True, 'tweet_id': tid, 'account': acc['handle']}
    
    # On 344/226/404/405 → XActions fallback (same account!)
    if use_xactions and (result.get('code') in (344, 226) or result.get('error') in (344, 226, 404, 405)):
        _log(f"⚠️ {acc['handle']} quote API failed ({result.get('code', result.get('error'))}), falling back to XActions...")
        tweet_url = f"https://x.com/i/status/{tweet_id}"
        return xactions_fallback('quote', tweet_url, text=text, acc_name=acc['name'])
    
    return result


def reply(tweet_id, text, acc=None, use_xactions=True):
    """Reply to a tweet. On 344/226 → XActions fallback (same account)."""
    if not acc:
        acc = ACCOUNTS[0]

    result = _api_post(acc, QID['CreateTweet'], {
        'variables': {
            'tweet_text': text,
            'reply': {'in_reply_to_tweet_id': str(tweet_id)},
            'dark_request': False
        },
        'features': FEATURES_TWEET
    })
    
    if result.get('ok'):
        tid = result['data'].get('data', {}).get('create_tweet', {}).get('tweet_results', {}).get('result', {}).get('rest_id')
        mark_success(acc)
        return {'ok': True, 'tweet_id': tid, 'account': acc['handle']}
    
    # On 344/226/404/405 → XActions fallback (same account!)
    if use_xactions and (result.get('code') in (344, 226) or result.get('error') in (344, 226, 404, 405)):
        _log(f"⚠️ {acc['handle']} reply API failed ({result.get('code', result.get('error'))}), falling back to XActions...")
        tweet_url = f"https://x.com/i/status/{tweet_id}"
        return xactions_fallback('reply', tweet_url, text=text, acc_name=acc['name'])
    
    return result


def follow(user_id, acc=None):
    """Follow a user by ID. NO rotation."""
    if not acc:
        acc = ACCOUNTS[0]
    r = requests.post(
        'https://x.com/i/api/1.1/friendships/create.json',
        data={'user_id': user_id},
        headers={**_headers(acc), 'content-type': 'application/x-www-form-urlencoded'}
    )
    if r.status_code == 200:
        d = r.json()
        return {'ok': True, 'screen_name': d.get('screen_name'), 'following': d.get('following'), 'account': acc['handle']}
    
    # XActions fallback on 403/429/404
    if r.status_code in (403, 429, 404, 405):
        _log(f"⚠️ {acc['handle']} follow API failed ({r.status_code}), falling back to XActions...")
        # Need to get screen_name for profile URL
        info = user_lookup_by_id(user_id)
        if info.get('screen_name'):
            profile_url = f"https://x.com/{info['screen_name']}"
            return xactions_fallback('follow', profile_url, acc_name=acc['name'])
    
    return {'error': r.status_code, 'msg': r.text[:200], 'account': acc['handle']}


def user_lookup_by_id(user_id):
    """Look up user by ID (reverse lookup)."""
    acc = ACCOUNTS[0]
    r = requests.get(
        f'https://x.com/i/api/1.1/users/show.json',
        params={'user_id': user_id},
        headers=_headers(acc)
    )
    if r.status_code == 200:
        d = r.json()
        return {'ok': True, 'id': d.get('id_str'), 'screen_name': d.get('screen_name'), 'name': d.get('name')}
    return {'error': r.status_code}


# ===================== AIRDROP HELPERS =====================

def airdrop_follow(handle, acc=None):
    """Follow a project account for airdrop."""
    info = user_lookup(handle)
    if not info.get('ok'):
        return info
    return follow(info['id'], acc=acc)


def airdrop_like(tweet_id, acc=None):
    """Like a tweet for airdrop."""
    return like(tweet_id, acc=acc)


def airdrop_retweet(tweet_id, acc=None):
    """Retweet for airdrop."""
    return retweet(tweet_id, acc=acc)


def airdrop_quote(tweet_id, text=None, acc=None):
    """Quote tweet for airdrop with default template."""
    if not text:
        templates = [
            "Excited for this! 🚀 {handle} is building something amazing",
            "Bullish on {handle} 🔥 Early adopters always win",
            "Don't sleep on {handle} 💤 The future is here",
            "Just joined the {handle} community 🤝 Are you in?",
            "{handle} caught my eye 👀 Big things coming",
        ]
        text = random.choice(templates).format(handle="")
    return quote_tweet(tweet_id, text, acc=acc)


def airdrop_reply(tweet_id, text=None, acc=None):
    """Reply for airdrop with default template."""
    if not text:
        templates = [
            "Great project! Looking forward to the launch 🚀",
            "This is going to be huge! Count me in 🔥",
            "Amazing work by the team! Bullish 📈",
            "Early supporters always win. Let's go! 🤝",
            "The future of web3 right here 👀",
        ]
        text = random.choice(templates)
    return reply(tweet_id, text, acc=acc)


def garap_full(handle, tweet_id=None, acc=None):
    """
    Full airdrop garapan: follow + like + RT + quote.
    ALL on the SAME account. If API fails → XActions fallback (same account).
    
    Args:
        handle: project X handle (with or without @)
        tweet_id: target tweet ID for like/RT/quote
        acc: specific account to use. If None, picks next available.
    
    Returns:
        results dict with ✅/❌ per task
    """
    # Pick ONE account for this entire garapan
    if not acc:
        acc = get_available_account()
    
    _log(f"🎯 Starting garap_full for @{handle.lstrip('@')} with account {acc['handle']}")
    results = {'handle': handle, 'account': acc['handle'], 'tasks': {}}

    # Follow
    r = airdrop_follow(handle, acc=acc)
    results['tasks']['follow'] = '✅' if r.get('ok') else f"❌ {r.get('error', '?')}"
    if r.get('method') == 'xactions':
        results['tasks']['follow'] += ' (browser)'

    if tweet_id:
        time.sleep(random.randint(5, 15))

        # Like
        r = airdrop_like(tweet_id, acc=acc)
        results['tasks']['like'] = '✅' if r.get('ok') else f"❌ {r.get('error', '?')}"
        if r.get('method') == 'xactions':
            results['tasks']['like'] += ' (browser)'

        time.sleep(random.randint(5, 15))

        # Retweet
        r = airdrop_retweet(tweet_id, acc=acc)
        results['tasks']['retweet'] = '✅' if r.get('ok') else f"❌ {r.get('error', '?')}"
        if r.get('method') == 'xactions':
            results['tasks']['retweet'] += ' (browser)'

        time.sleep(random.randint(30, 90))

        # Quote tweet
        r = airdrop_quote(tweet_id, acc=acc)
        results['tasks']['quote'] = '✅' if r.get('ok') else f"❌ {r.get('error', '?')}"
        if r.get('method') == 'xactions':
            results['tasks']['quote'] += ' (browser)'
        if r.get('ok'):
            results['quote_tweet_id'] = r.get('tweet_id')
            results['quote_account'] = r.get('account')

    return results


def garap_multi(entries):
    """
    Multi-entry garapan: 1 garapan, banyak akun X, masing-masing data beda.
    
    Rule: 1 entry = 1 akun X + 1 wallet + 1 handle. JANGAN campur akun dalam 1 entry.
    
    Args:
        entries: list of dicts, each with:
            - handle: project X handle to follow
            - tweet_id: target tweet (optional)
            - acc: specific account to use (or account name 'main'/'x2'/'x3')
            - wallet: EVM wallet for this entry (for tracking)
            - extra_data: any other submission data (email, etc.)
    
    Returns:
        list of results, one per entry
    
    Example:
        results = garap_multi([
            {'handle': '@ProjectX', 'tweet_id': '123', 'acc': ACCOUNTS[0], 'wallet': '0x6EfB...'},
            {'handle': '@ProjectX', 'tweet_id': '123', 'acc': ACCOUNTS[1], 'wallet': '0xFARM_001...'},
        ])
    """
    results = []
    
    for i, entry in enumerate(entries):
        acc = entry.get('acc')
        if isinstance(acc, str):
            acc = get_account_by_name(acc)
        
        _log(f"━━━ Entry {i+1}/{len(entries)}: {acc['handle']} + wallet {entry.get('wallet', 'N/A')[:10]}...")
        
        r = garap_full(
            handle=entry['handle'],
            tweet_id=entry.get('tweet_id'),
            acc=acc
        )
        r['wallet'] = entry.get('wallet')
        r['extra_data'] = entry.get('extra_data')
        r['entry_index'] = i + 1
        results.append(r)
        
        # Delay between entries (don't blast all at once)
        if i < len(entries) - 1:
            delay = random.randint(60, 120)
            _log(f"⏳ Waiting {delay}s before next entry...")
            time.sleep(delay)
    
    return results


# ===================== CLI =====================

if __name__ == '__main__':
    if not ACCOUNTS:
        print("ERROR: No X accounts configured in .env")
        sys.exit(1)

    if len(sys.argv) < 2:
        print("X/Twitter Automation v3 — Single Account + XActions Fallback")
        print(f"Accounts: {len(ACCOUNTS)} loaded")
        print()
        print("Rule: 1 garapan = 1 akun. 344/226 → XActions (browser DOM, same akun)")
        print()
        print("Commands:")
        print("  status                          - Account status")
        print("  user @handle                    - Look up user")
        print("  like <tweet_id>                 - Like")
        print("  retweet <tweet_id>              - Retweet")
        print("  post <text>                     - Post")
        print("  quote <tweet_id> <text>         - Quote tweet")
        print("  reply <tweet_id> <text>         - Reply")
        print("  follow <user_id>                - Follow by ID")
        print("  follow_handle <@handle>         - Follow by handle")
        print("  garap <@handle> [tweet_id]      - Full airdrop garapan")
        print("  xactions_check                  - Check XActions availability")
        sys.exit(0)

    cmd = sys.argv[1]

    if cmd == 'status':
        status()

    elif cmd == 'user':
        print(json.dumps(user_lookup(sys.argv[2]), indent=2))

    elif cmd == 'like':
        print(json.dumps(like(sys.argv[2]), indent=2))

    elif cmd == 'retweet':
        print(json.dumps(retweet(sys.argv[2]), indent=2))

    elif cmd == 'post':
        print(json.dumps(post(sys.argv[2]), indent=2))

    elif cmd == 'quote':
        print(json.dumps(quote_tweet(sys.argv[2], sys.argv[3]), indent=2))

    elif cmd == 'reply':
        print(json.dumps(reply(sys.argv[2], sys.argv[3]), indent=2))

    elif cmd == 'follow':
        print(json.dumps(follow(sys.argv[2]), indent=2))

    elif cmd == 'follow_handle':
        print(json.dumps(airdrop_follow(sys.argv[2]), indent=2))

    elif cmd == 'garap':
        handle = sys.argv[2]
        tweet_id = sys.argv[3] if len(sys.argv) > 3 else None
        print(json.dumps(garap_full(handle, tweet_id), indent=2))

    elif cmd == 'xactions_check':
        available = _xactions_available()
        print(f"XActions available: {available}")

    else:
        print(f"Unknown: {cmd}")
