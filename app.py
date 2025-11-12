import streamlit as st
from datetime import datetime
import time, json, re, folium
from streamlit_folium import st_folium
from llm_client import GeminiClient
from prompts import DECOMPOSE_PROMPT, SUBTASK_PROMPT, FINAL_PROMPT
from tools import AVAILABLE_TOOLS, geocode_place, find_nearby_osm, get_weather_for_city, estimate_costs
from logger import log

st.set_page_config(page_title="Business Agent", layout="wide")
st.title(" Business Planning Agent")

if "memory" not in st.session_state:
    st.session_state.memory = []
if "run_logs" not in st.session_state:
    st.session_state.run_logs = []

client = GeminiClient()


col_left, col_right = st.columns([3, 1])
with col_left:
    idea = st.text_area(
        "Enter your business query:",
        height=140,
        value="Open an ice cream parlor in Raidurgam, Hyderabad"
    )
    temp = st.slider("Model temperature", 0.0, 0.8, 0.2)
    max_subtasks = st.number_input("Maximum subtasks", 3, 10, 5)
    run_btn = st.button(" Run Business Agent")

with col_right:
    st.markdown("###  Tools Available")
    for k, v in AVAILABLE_TOOLS.items():
        st.markdown(f"- **{k}**: {v}")
    st.markdown("---")
    st.markdown("###  Execution Log")
    log_box = st.empty()

def append_run_log(item: dict):
    st.session_state.run_logs.append(item)
    log(item)

def render_log_box():
    lines = []
    for i, r in enumerate(st.session_state.run_logs[-20:], start=1):
        t = r.get("time", "")
        lines.append(f"{i}. [{t}] {r.get('step')} → {r.get('status')} (tools={r.get('tools', [])})")
    log_box.markdown("```\n" + "\n".join(lines) + "\n```")

def safe_extract_json(text):
    """Extract valid JSON safely from model output."""
    try:
        return json.loads(text)
    except:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            cleaned = re.sub(r",\s*([\]}])", r"\1", match.group(0))
            try:
                return json.loads(cleaned)
            except:
                pass
    return None

def decompose(idea):
    tools_text = "\n".join([f"{k}: {v}" for k, v in AVAILABLE_TOOLS.items()])
    prompt = DECOMPOSE_PROMPT.format(idea=idea, tools_list=tools_text)
    raw = client.generate(prompt, temperature=temp)

    append_run_log({"time": datetime.utcnow().isoformat(), "step": "decompose", "status": "received"})
    parsed = safe_extract_json(raw)

    if not parsed or "subtasks" not in parsed or not parsed["subtasks"]:
        return None  

    subtasks = []
    for i, s in enumerate(parsed["subtasks"][:max_subtasks]):
        subtasks.append({
            "id": s.get("id", f"step_{i+1}"),
            "title": s.get("title", f"Step {i+1}"),
            "instruction": s.get("instruction", "Explain this step.")
        })
    return subtasks
def run_subtask(idea, task, context_text):
    step = task["title"]
    tools_text = "\n".join([f"{k}: {v}" for k, v in AVAILABLE_TOOLS.items()])
    prompt = SUBTASK_PROMPT.format(
        tools_list=tools_text,
        idea=idea,
        task_id=task["id"],
        task_title=task["title"],
        task_instruction=task["instruction"],
        context=context_text or "None"
    )

    append_run_log({"time": datetime.utcnow().isoformat(), "step": step, "status": "running", "tools": []})
    try:
        raw = client.generate(prompt)
        parsed = safe_extract_json(raw) or {}
    except Exception as e:
        print(f"[ERROR] LLM failed: {e}")
        parsed = {}

    result_text = parsed.get("result_text", "")
    reasoning = parsed.get("business_reasoning", "")
    used_tools = parsed.get("used_tools", [])
    extra_text, city = "", None

    if " in " in idea.lower():
        city = idea.lower().split(" in ")[-1].split(",")[0].strip()

    try:
        if any(t in used_tools for t in ["geocode_place", "teleport_city_data"]) and city:
            geo = geocode_place(city)
            teleport = teleport_city_data(city)
            if geo:
                extra_text += f"\n###  Demographics for {city.title()}\nLat: {geo['lat']:.3f}, Lon: {geo['lon']:.3f}\n"
            if teleport:
                pop = teleport.get("population", "N/A")
                income = teleport.get("average_income", "N/A")
                extra_text += f"Population: {pop}, Avg. Income: {income}\n"

        if any(t in used_tools for t in ["find_nearby_osm", "geocode_place"]) and city:
            geo = geo or geocode_place(city)
            if geo:
                competitors = find_nearby_osm(geo["lat"], geo["lon"], "restaurant", radius=2000)
                if competitors:
                    extra_text += "\n###  Competitors Nearby\n"
                    for p in competitors[:5]:
                        extra_text += f"- {p['name']} ({p['lat']:.3f}, {p['lon']:.3f})\n"
                    extra_text += "These businesses represent current local competition.\n"

        if any(t in used_tools for t in ["estimate_startup_cost", "finance", "estimate_costs"]):
            business_type = next(
                (w for w in ["restaurant", "gym", "cafe", "salon", "clinic", "store", "retail", "tech_startup"]
                if w in idea.lower()), 
                "business"
            )
            city = None
            if " in " in idea.lower():
                city = idea.lower().split(" in ")[-1].split(",")[0].strip()

            population = None
            if "demographics" in context_text.lower():
                import re
                pop_match = re.search(r"population[^\d]*(\d[\d,]*)", context_text.lower())
                if pop_match:
                    try:
                        population = int(pop_match.group(1).replace(",", ""))
                    except:
                        pass

            try:
                est = estimate_costs(city or "unknown city", population, business_type)
                extra_text += (
                    f"\n###  Estimated Costs ({business_type.title()} in {est['city']})\n"
                    f"- **CAPEX (Startup Investment):** ${est['capex_usd']:,.0f}\n"
                    f"- **Monthly OPEX:** ${est['opex_usd']:,.0f}\n"
                    f"- **Cost of Living Index:** {est['cost_of_living']}\n"
                    f"\n**Business Reasoning:** {est['reasoning']}\n"
                )
                used_tools += ["estimate_costs"]
            except Exception as e:
                extra_text += f"\n Cost estimation unavailable due to: {e}\n"


    except Exception as tool_err:
        print(f"[WARN] Tool error in step '{step}': {tool_err}")

    final_result = f"###  {step}\n\n**Data Insights:**\n{extra_text}\n\n**Reasoning:** {reasoning}\n\n{result_text}"

    st.session_state.memory.append({"id": task["id"], "title": step, "output": final_result, "used_tools": used_tools})
    append_run_log({"time": datetime.utcnow().isoformat(), "step": step, "status": "completed", "tools": used_tools})

    return final_result, used_tools


def aggregate_final(idea, context_text):
    tools_text = "\n".join([f"{k}: {v}" for k, v in AVAILABLE_TOOLS.items()])
    prompt = FINAL_PROMPT.format(idea=idea, all_context=context_text, tools_list=tools_text)
    raw = client.generate(prompt, temperature=temp)
    append_run_log({"time": datetime.utcnow().isoformat(), "step": "final_summary", "status": "completed"})
    return raw

if run_btn:
    st.session_state.memory = []
    st.session_state.run_logs = []
    render_log_box()

    st.info(" Decomposing your business idea into actionable steps...")
    subtasks = decompose(idea)

    if not subtasks:
        st.error("❌ Unable to decompose idea into tasks. Please refine your input (e.g., 'Start an ice cream parlor in Mumbai').")
        append_run_log({"time": datetime.utcnow().isoformat(), "step": "decompose", "status": "failed"})
        render_log_box()
        st.stop()

    st.success(f" Decomposed into {len(subtasks)} subtasks.")
    context_text = ""
    left_panel = st.container()
    map_container = left_panel.empty()

    for idx, task in enumerate(subtasks, start=1):
        left_panel.subheader(f"Step {idx}: {task['title']}")
        full_result, used_tools = run_subtask(idea, task, context_text)
        context_text += f"\nStep {idx} - {task['title']}:\n{full_result}\n"
        left_panel.write(full_result)
        render_log_box()

        # Display map if applicable
        '''if any(t in used_tools for t in ["geocode_place", "find_nearby_osm"]) and " in " in idea.lower():
            city = idea.lower().split(" in ")[-1].split(",")[0].strip()
            geo = geocode_place(city)
            if geo:
                m = folium.Map(location=[geo["lat"], geo["lon"]], zoom_start=13)
                folium.Marker([geo["lat"], geo["lon"]], tooltip=city, icon=folium.Icon(color="blue")).add_to(m)
                places = find_nearby_osm(geo["lat"], geo["lon"], "restaurant", radius=2000)
                for p in places[:5]:
                    folium.Marker([p["lat"], p["lon"]], tooltip=p["name"], icon=folium.Icon(color="red")).add_to(m)
                map_container.write("###  Competitor Map")
                st_folium(m, width=700, height=350)
        time.sleep(0.5)'''

    # Generate Final Plan
    st.info(" Generating final integrated business report...")
    final = aggregate_final(idea, context_text)
    left_panel.markdown("##  Final Business Plan Summary")
    left_panel.write(final)

    render_log_box()
    st.success("All subtasks completed successfully ")
