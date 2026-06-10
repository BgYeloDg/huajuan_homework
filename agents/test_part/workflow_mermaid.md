---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	ingest(ingest)
	parse(parse)
	retrieve(retrieve)
	evaluate(evaluate)
	plagiarism(plagiarism)
	analyze(analyze)
	recommend(recommend)
	validate(validate)
	early_warning(early_warning)
	student_profile(student_profile)
	retry_plan(retry_plan)
	question_gen(question_gen)
	tutor_advice(tutor_advice)
	generate(generate)
	supervisor_router(supervisor_router)
	__end__([<p>__end__</p>]):::last
	__start__ --> ingest;
	analyze --> recommend;
	early_warning --> supervisor_router;
	evaluate --> plagiarism;
	ingest --> parse;
	parse --> retrieve;
	plagiarism -. &nbsp;to_analyze&nbsp; .-> analyze;
	plagiarism -. &nbsp;skip_analyze&nbsp; .-> validate;
	question_gen --> supervisor_router;
	recommend --> validate;
	retrieve --> evaluate;
	retry_plan --> supervisor_router;
	student_profile --> supervisor_router;
	supervisor_router -.-> __end__;
	supervisor_router -.-> early_warning;
	supervisor_router -.-> generate;
	supervisor_router -.-> question_gen;
	supervisor_router -.-> retry_plan;
	supervisor_router -.-> student_profile;
	supervisor_router -.-> tutor_advice;
	tutor_advice --> supervisor_router;
	validate -.-> __end__;
	validate -.-> early_warning;
	validate -.-> generate;
	validate -.-> question_gen;
	validate -.-> retry_plan;
	validate -.-> student_profile;
	validate -.-> tutor_advice;
	generate --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
