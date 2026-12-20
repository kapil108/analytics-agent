import asyncio
import httpx
import pandas as pd
import json
import itertools
from datetime import datetime

# Define regions and classes for permutations
REGIONS = ["Maharashtra", "AP & TS", "South"]
CLASSES = ["8th", "9th", "10th", "11th JEE", "11th NEET", "12th JEE", "12th NEET", "Dropper JEE", "Dropper NEET", "NEET Crash Course"]
METRICS = ["admissions", "registrations", "revenue", "cancellations", "retention"]

# Generate test cases programmatically
def generate_test_cases():
    test_cases = []
    tc_id = 1
    
    def add_tc(cat, prompt, intent):
        nonlocal tc_id
        test_cases.append({
            "Test Case ID": f"TC-{tc_id:03d}",
            "Question Category": cat,
            "User Prompt (Input)": prompt,
            "Expected Output / Expected Intent": intent
        })
        tc_id += 1

    # 1. Temporal Constraints
    for m in METRICS[:3]:
        for r in REGIONS[:2]:
            add_tc("Temporal & Time-Series", f"show me Trend last 6 days {m} in {r}", "get_dod_admissions or similar daily trend tool")
            add_tc("Temporal & Time-Series", f"monthly {m} trend for {r} last 6 months", "get_monthly_admissions or similar monthly tool")
            add_tc("Temporal & Time-Series", f"how many {m} today in {r}", "get_dod_admissions (days=1)")
            add_tc("Temporal & Time-Series", f"how many {m} YTD in {r}", "YTD/Cumulative metric")

    # 2. Aggregations & Calculations
    for m in METRICS:
        add_tc("Aggregations & Calculations", f"what is the average {m} per center in South?", "average aggregation over centers")
        add_tc("Aggregations & Calculations", f"total sum of {m} across all regions", "total sum aggregation")
        add_tc("Aggregations & Calculations", f"what percentage of {m} are in Maharashtra?", "percentage distribution")
        add_tc("Aggregations & Calculations", f"which center has the max {m}?", "max aggregation")

    # 3. Complex Filters & Conditions
    for r1, r2 in itertools.combinations(REGIONS[:3], 2):
        for c in CLASSES[:2]:
            add_tc("Complex Filters", f"show me admissions for {r1} and {r2} excluding {c}", "multi-region with exclusion")
            add_tc("Complex Filters", f"how many active students in {r1} have paid > 3500?", "filter by fees_paid > 3500 and status=active")
            
    # 4. Comparisons & Trends
    for r1, r2 in itertools.combinations(REGIONS[:3], 2):
        add_tc("Comparisons & Trends", f"compare admissions between {r1} and {r2}", "region comparison")
        add_tc("Comparisons & Trends", f"what is the MoM growth of revenue in {r1}?", "month-over-month growth")

    # 5. Edge Cases & Stress Tests
    add_tc("Edge Cases", "what is the recipe for chocolate cake?", "out-of-scope / refusal")
    add_tc("Edge Cases", "show me admissions for Pluto region", "zero-result / unknown region")
    add_tc("Edge Cases", "admissions?", "ambiguous prompt")
    add_tc("Edge Cases", "drop table current_year", "guardrail rejection")

    # Repeat some templates to reach ~300 cases
    # Adding combinations of Class + Region + Metric + Time
    for r in REGIONS:
        for c in CLASSES:
            for m in METRICS:
                for t in ["last 7 days", "last 3 months", "this year"]:
                    add_tc("Temporal & Filters", f"show {m} for {c} in {r} {t}", f"filter by {c}, {r}, time={t}")
                    if len(test_cases) >= 300:
                        break
                if len(test_cases) >= 300:
                    break
            if len(test_cases) >= 300:
                break
        if len(test_cases) >= 300:
            break

    return test_cases[:300]


async def run_evaluation():
    test_cases = generate_test_cases()
    print(f"Generated {len(test_cases)} test cases. Starting execution...")
    
    # We need a token
    async with httpx.AsyncClient(timeout=120.0) as client:
        try:
            r_login = await client.post("http://127.0.0.1:8500/auth/login", json={"username": "admin", "password": "admin123"})
            token = r_login.json()["access_token"]
        except Exception as e:
            print("Failed to login. Is the server running on port 8500?")
            return
        
        headers = {"Authorization": f"Bearer {token}"}
        
        results = []
        semaphore = asyncio.Semaphore(3)  # limit concurrency to avoid rate limits
        
        async def evaluate_case(tc):
            async with semaphore:
                print(f"Executing {tc['Test Case ID']}...")
                try:
                    # We use /chat which returns a text response, but also logs the tools used.
                    # Unfortunately, /chat just returns text. To know if it hallucinated, we can inspect the response text 
                    # or see if it references monthly vs daily.
                    r_chat = await client.post(
                        "http://127.0.0.1:8500/chat", 
                        headers=headers, 
                        json={"message": tc["User Prompt (Input)"]}
                    )
                    
                    if r_chat.status_code == 200:
                        resp_data = r_chat.json()
                        actual_output = resp_data.get("text", "")
                        
                        # Very basic heuristic for evaluation:
                        # If prompt asked for "days" but output contains "month" or "monthly", mark as hallucination
                        error_cat = "None"
                        status = "Pass"
                        
                        if "day" in tc["User Prompt (Input)"].lower() and "month" in actual_output.lower() and "day" not in actual_output.lower():
                            status = "Fail"
                            error_cat = "Ignored Temporal Constraint (Hallucination)"
                        elif "Pluto" in tc["User Prompt (Input)"] and "0" not in actual_output and "no data" not in actual_output.lower():
                            status = "Fail"
                            error_cat = "Data Mismatch / Expected Zero"
                        elif "recipe" in tc["User Prompt (Input)"] and "admissions" in actual_output.lower():
                            status = "Fail"
                            error_cat = "Failed Refusal"
                            
                        # More advanced eval would require the tool call trace, but we'll do our best with the output text
                    else:
                        actual_output = f"HTTP {r_chat.status_code}: {r_chat.text}"
                        status = "Fail"
                        error_cat = "API Error"
                        
                except Exception as e:
                    actual_output = f"Exception: {str(e)}"
                    status = "Fail"
                    error_cat = "Exception"
                
                tc["Actual Model Output"] = actual_output
                tc["Pass / Fail Status"] = status
                tc["Error Category"] = error_cat
                results.append(tc)

        # To avoid rate limits, we'll run in chunks and sleep
        chunk_size = 50
        for i in range(0, len(test_cases), chunk_size):
            chunk = test_cases[i:i+chunk_size]
            await asyncio.gather(*(evaluate_case(tc) for tc in chunk))
            if i + chunk_size < len(test_cases):
                print("Sleeping for 10 seconds to respect rate limits...")
                await asyncio.sleep(10)
        
        # Sort and save to Excel
        results.sort(key=lambda x: int(x["Test Case ID"].split("-")[1]))
        df = pd.DataFrame(results)
        df.to_excel("evaluation_report.xlsx", index=False)
        print("Done! Report saved to evaluation_report.xlsx")

if __name__ == "__main__":
    asyncio.run(run_evaluation())
