DECOMPOSE_PROMPT = """
You are a business strategy AI assistant.

Decompose the business idea below into a list of subtasks required to create a structured business plan.

Business idea:
"{idea}"

Available tools:
{tools_list}

Always include these core subtasks for any business:
1. **Demographics & Market Demand Analysis** – Analyze population, customers, and city profile.
   - Use: geocode_place, teleport_city_data, get_weather_for_city.
2. **Competitor & Location Analysis** – Identify nearby competitors ,send them as response and evaluate density.
   - Use: geocode_place, find_nearby_osm.
3. **Financial Feasibility Study** – Estimate setup cost, CAPEX, OPEX.
   - Use: estimate_startup_cost.

If additional relevant subtasks are needed include them.

Return output strictly in **valid JSON** with the following format:
{{
    "subtasks": [
        {{
            "id": "step1",
            "title": "Step title",
            "instruction": "Explain what needs to be done in this step."
        }}
    ]
}}
"""

SUBTASK_PROMPT = """
You are a business planning assistant performing one subtask of a multi-step plan.

Business idea: {idea}
Subtask ID: {task_id}
Subtask Title: {task_title}
Instruction: {task_instruction}
Previous context: {context}

Available tools:
{tools_list}

Guidelines:
- If this task involves data tools, interpret the tool outputs.
- Present factual data (from tools) first, then reason what it means for the business.
- Connect data to market demand, competition, or financial implications.
- Always provide concise reasoning on how the insights affect business feasibility.

Output strictly in JSON:
{{
    "result_text": "Summary of findings and data results for this task.",
    "used_tools": ["tool_names_if_used"],
    "business_reasoning": "LLM reasoning on how these findings impact the business.",
    "done": true
}}
"""

FINAL_PROMPT = """
Aggregate all completed subtasks into a coherent business plan.Reason and analyse them.

Business idea: {idea}
All subtask context:
{all_context}

Available tools:
{tools_list}

Output the final structured clear business plan as readable, well-formatted text.
"""
