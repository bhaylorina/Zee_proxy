from flask import Flask, redirect, Response, request
import httpx
import json
import os

app = Flask(__name__)
@app.route('/')
def home():
    return "Server is awake!", 200
    

# --- Load Credentials ---
def load_credentials():
    file_name = "credzeetv.json"
    if not os.path.exists(file_name): return None
    with open(file_name, 'r') as file: return json.load(file)

# --- Zee5 API Hit Function ---
def fetch_from_zee5(channel_id):
    creds = load_credentials()
    if not creds: return None

    zee_url = "https://spapi.zee5.com/singlePlayback/v2/getDetails/secure"
    zee_params = {
        'device_id': creds['device_id'], 'check_parental_control': "false", 'country': "IN",
        'platform_name': "ctv_android", 'channel_id': channel_id, 'state': "IN",
        'translation': "en", 'display_language': "en", 'user_language': "hi,en",
        'app_version': "5.90.4", 'gender': "Male", 'age': "0", 'brand': "samsung",
        'model': "SM-S928B", 'version': "15", 'is_marketing': "0", 'is_latest': "0",
        'is_kids_profile': "false", 'preferred_ranked_languages': "en,hi"
    }
    zee_payload = {
        "x-access-token": creds['x_access_token'], "Authorization": creds['authorization_bearer'],
        "X-Z5-Guest-Token": "", "x-dd-token": creds['x_dd_token']
    }
    zee_headers = {
        'user-agent': "com.graymatrix.did;Android TV;5.90.4(203231001);Android(17);samsung(SM-S928B)",
        'g_id': creds['g_id'], 'x-z5-appversion': "5.90.4", 'x-z5-appplatform': "Android TV",
        'x-user-type': "registered", 'x-access-token': creds['x_access_token'],
        'x-z5-device-id': creds['device_id'], 'authorization': creds['authorization_bearer'],
        'profile-id': creds['uid'], 'content-type': "application/json; charset=utf-8",
        'accept-encoding': "gzip"
    }

    try:
        with httpx.Client(http2=True, timeout=8.0) as client:
            resp = client.post(zee_url, params=zee_params, content=json.dumps(zee_payload), headers=zee_headers)
            if resp.status_code == 200:
                return resp.json()
    except Exception as e:
        print(f"[-] API Error for {channel_id}: {e}")
    return None

# ==============================================================
# ROUTE 1: FAST 302 REDIRECTOR (For Player)
# ==============================================================
@app.route('/play/<channel_file>')
def play_channel(channel_file):
    channel_id = channel_file.replace(".m3u8", "")
    print(f"\n[+] Playing Channel: {channel_id}")
    
    zee_data = fetch_from_zee5(channel_id)
    if zee_data and 'keyOsDetails' in zee_data:
        # Zee5 se jo URL mila, seedha uthao (koi replace nahi, koi CDN check nahi)
        url = zee_data['keyOsDetails']['video_token']
        
        print(f"[+] Redirecting to Direct Stream...")
        return redirect(url, code=302)
    else:
        print("[-] Blocked or Invalid Channel.")
        return "Channel not available", 404

# ==============================================================
# ROUTE 2: AUTO-FETCH M3U PLAYLIST GENERATOR
# ==============================================================
@app.route('/playlist.m3u')
def get_playlist():
    meta_file = "channels_meta.json"
    
    # AGAR META FILE NAHI HAI, TOH ZEE5 SE REAL DETAILS FETCH KARENGE
    if not os.path.exists(meta_file):
        print("\n[*] First time setup: Fetching REAL Names and Logos from Zee5. Please wait...")
        if not os.path.exists("channels.json"):
            return "channels.json not found", 404
            
        with open("channels.json", "r") as f:
            ch_ids = json.load(f)
            
        meta_data = []
        for ch_id in ch_ids:
            print(f"[*] Fetching details for: {ch_id}")
            data = fetch_from_zee5(ch_id)
            
            if data and 'assetDetails' in data:
                name = data['assetDetails'].get('title', ch_id)
                logo = data['assetDetails'].get('image_url', '')
                meta_data.append({"id": ch_id, "name": name, "logo": logo})
            else:
                # Agar fail ho jaye ya available na ho
                meta_data.append({"id": ch_id, "name": ch_id, "logo": ""})
                
        # Save real data so we don't fetch it again
        with open(meta_file, "w") as f:
            json.dump(meta_data, f, indent=4)
        print("[+] Real Metadata saved successfully!\n")

    # READ FROM SAVED META FILE
    with open(meta_file, "r") as f:
        channels = json.load(f)

    base_url = request.host_url.rstrip('/')
    m3u_content = "#EXTM3U\n"
    group_logo = "https://yt3.googleusercontent.com/lyA_tGOMIiCHSVvdjC8ExJE3BsXMjyjipa1vL5g736p7Gu1mAkTDqLbMttOYMVdgvEs0NYEtZw=s900-c-k-c0x00ffffff-no-rj"
    tv_ua = "com.graymatrix.did;Android TV;5.90.4(203231001);Android(17);samsung(SM-S928B)"

    for ch in channels:
        ch_id = ch["id"]
        ch_name = ch["name"]
        ch_logo = ch["logo"]
        
        # Fallback logo if Zee5 didn't provide one
        if not ch_logo:
            ch_logo = "https://seeklogo.com/images/Z/zee5-logo-A38311B68F-seeklogo.com.png"

        play_url = f"{base_url}/play/{ch_id}.m3u8"
        
        m3u_content += f"""#EXTINF:-1 tvg-id="{ch_id}" tvg-name="{ch_name}" tvg-logo="{ch_logo}" tvg-category="Entertainment" group-title="ZEE5 Premium" group-logo="{group_logo}", {ch_name}
#EXTVLCOPT:http-user-agent={tv_ua}
{play_url}
"""
    return Response(m3u_content, mimetype='application/x-mpegURL')

if __name__ == "__main__":
    print("\nðŸš€ ZEE5 ULTIMATE IPTV SERVER RUNNING! ðŸš€\n")
    app.run(host='0.0.0.0', port=5000, debug=False)
