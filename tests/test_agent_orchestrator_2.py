from rdf.agents.orchestrator import answer_question

QUESTIONS = [
    "What is the capacity of Tank-B001?",
    "What instruments does the tank have?",
    "Does B001 have level monitoring?",
    "Explain why LSHH102A belongs to Tank-B001",
    "Explain path for PSH102",
    "What is the maintenance history of Tank-B001?",
]

for q in QUESTIONS:
    print("=" * 80)
    print("QUESTION:", q)
    result = answer_question(q)
    print("ANSWER:", result["answer"])
    print("TRACE:", result["tool_calls"])