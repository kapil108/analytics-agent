import httpx

def run():
    print("Logging in to get admin token...")
    try:
        r = httpx.post("http://localhost:8500/auth/login", json={"username": "admin", "password": "admin123"})
        r.raise_for_status()
        token = r.json().get("access_token")
        
        print("Triggering data refresh...")
        r2 = httpx.post("http://localhost:8500/refresh", headers={"Authorization": f"Bearer {token}"}, timeout=60.0)
        r2.raise_for_status()
        print("Success! Refresh results:")
        print(r2.json())
    except Exception as e:
        print("Error:", e)

if __name__ == "__main__":
    run()
