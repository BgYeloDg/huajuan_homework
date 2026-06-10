# Grading Workflow 工作流图

> 自动生成。可粘贴到 [Mermaid Live Editor](https://mermaid.live/) 查看。

## 详细版（带耗时与样式）

```mermaid
flowchart TD
    Start((Start)):::startNode
    End((End)):::endNode
    ingest["ingest<br/>(预估 1s)"]
    parse["parse<br/>(预估 3s)"]
    retrieve["retrieve<br/>(预估 5s)"]
    evaluate["evaluate<br/>(预估 8s)"]
    plagiarism["plagiarism<br/>(预估 3s)"]
    analyze["analyze<br/>(预估 5s)"]
    recommend["recommend<br/>(预估 3s)"]
    validate["validate<br/>(预估 1s)"]
    early_warning["early_warning<br/>(预估 2s)"]
    student_profile["student_profile<br/>(预估 2s)"]
    retry_plan["retry_plan<br/>(预估 3s)"]
    question_gen["question_gen<br/>(预估 4s)"]
    tutor_advice["tutor_advice<br/>(预估 3s)"]
    generate["generate<br/>(预估 3s)"]
    Start --> ingest
    analyze --> recommend
    early_warning --> student_profile
    evaluate --> plagiarism
    ingest --> parse
    parse --> retrieve
    plagiarism -->|"to_analyze"| analyze
    plagiarism -->|"skip_analyze"| validate
    question_gen --> tutor_advice
    recommend --> validate
    retrieve --> evaluate
    retry_plan --> question_gen
    student_profile --> retry_plan
    tutor_advice --> generate
    validate --> early_warning
    generate --> End

    classDef startNode fill:#4caf50,color:#fff,stroke:#2e7d32,stroke-width:2px;
    classDef endNode fill:#f44336,color:#fff,stroke:#c62828,stroke-width:2px;
```

## 流转版（纯净节点控制流）

```mermaid
flowchart TD
    Start([Start])
    End([End])

    ingest[ingest]
    parse[parse]
    retrieve[retrieve]
    evaluate[evaluate]
    plagiarism[plagiarism]
    analyze[analyze]
    recommend[recommend]
    validate[validate]
    early_warning[early_warning]
    student_profile[student_profile]
    retry_plan[retry_plan]
    question_gen[question_gen]
    tutor_advice[tutor_advice]
    generate[generate]

    Start --> ingest
    analyze --> recommend
    early_warning --> student_profile
    evaluate --> plagiarism
    ingest --> parse
    parse --> retrieve
    plagiarism -->|to_analyze| analyze
    plagiarism -->|skip_analyze| validate
    question_gen --> tutor_advice
    recommend --> validate
    retrieve --> evaluate
    retry_plan --> question_gen
    student_profile --> retry_plan
    tutor_advice --> generate
    validate --> early_warning
    generate --> End
```