from app.models.interview import InterviewDomain
from app.models.job import JobPosting
from app.models.profile import CandidateProfile

_DOMAIN_QUESTION_BANK: dict[str, list[dict]] = {
    InterviewDomain.PYTHON.value: [
        {
            "topic": "Concurrency & AsyncIO",
            "prompt": (
                "Explain how Python's GIL affects CPU-bound vs I/O-bound workloads, and how you "
                "choose between asyncio, threading, and multiprocessing in production."
            ),
            "expected_concepts": [
                "gil",
                "asyncio",
                "multiprocessing",
                "threading",
                "io-bound",
                "cpu-bound",
            ],
            "rubric_points": [
                "Clarify GIL lock behavior on bytecode execution",
                "Distinguish I/O-bound (asyncio/threading) vs CPU-bound (multiprocessing)",
                "Mention event loop blocking risks and worker pools",
            ],
        },
        {
            "topic": "API Design & FastAPI Performance",
            "prompt": (
                "How do you structure a Python backend service for high reliability, input "
                "validation, and database session management under concurrent traffic?"
            ),
            "expected_concepts": [
                "pydantic",
                "validation",
                "dependency",
                "connection pool",
                "transaction",
                "async",
            ],
            "rubric_points": [
                "Schema validation and boundary error handling",
                "Database session lifecycle and connection pooling",
                "Idempotency, timeouts, or structured logging",
            ],
        },
        {
            "topic": "Memory Management & Data Structures",
            "prompt": (
                "Compare generators vs list comprehensions in Python and explain when you would "
                "use slots, dataclasses, or streaming iterators to control memory usage."
            ),
            "expected_concepts": [
                "generator",
                "yield",
                "lazy",
                "memory",
                "iterator",
                "slots",
            ],
            "rubric_points": [
                "Explain lazy evaluation vs eager allocation",
                "Discuss memory footprint on large datasets",
                "Provide a practical streaming or ETL example",
            ],
        },
        {
            "topic": "Testing & Observability",
            "prompt": (
                "Describe your strategy for unit testing, mocking external APIs, and diagnosing "
                "latency regressions in a Python microservice."
            ),
            "expected_concepts": [
                "pytest",
                "fixture",
                "mock",
                "profiling",
                "logging",
                "metrics",
            ],
            "rubric_points": [
                "Isolate external dependencies with fixtures/fakes",
                "Cover edge cases and contract tests",
                "Use profiling, tracing, or structured metrics",
            ],
        },
    ],
    InterviewDomain.JAVA.value: [
        {
            "topic": "JVM & Garbage Collection",
            "prompt": (
                "Explain how the JVM memory model works (heap, metaspace, stack) and how you "
                "tune garbage collection (e.g., G1GC or ZGC) for low-latency services."
            ),
            "expected_concepts": [
                "heap",
                "stack",
                "garbage collection",
                "g1gc",
                "pause",
                "metaspace",
            ],
            "rubric_points": [
                "Differentiate heap generations and thread stacks",
                "Compare throughput vs pause-time GC goals",
                "Mention heap dumps or GC log analysis",
            ],
        },
        {
            "topic": "Concurrency & Virtual Threads",
            "prompt": (
                "How do CompletableFuture, ExecutorService, and Java virtual threads compare for "
                "handling high-concurrency I/O workloads safely?"
            ),
            "expected_concepts": [
                "executor",
                "completablefuture",
                "virtual threads",
                "synchronized",
                "race condition",
                "thread pool",
            ],
            "rubric_points": [
                "Discuss thread pool sizing and backpressure",
                "Explain synchronization and avoiding deadlocks",
                "Highlight virtual threads benefits for blocking I/O",
            ],
        },
        {
            "topic": "Spring Boot & Persistence",
            "prompt": (
                "How do you prevent N+1 query problems in JPA/Hibernate and design clean "
                "transactional boundaries in a Spring Boot service?"
            ),
            "expected_concepts": [
                "transactional",
                "n+1",
                "fetch",
                "lazy",
                "index",
                "hibernate",
            ],
            "rubric_points": [
                "Explain lazy vs eager fetching pitfalls",
                "Use join fetch, entity graphs, or batching",
                "Keep transactions short and well-scoped",
            ],
        },
        {
            "topic": "Immutability & API Contracts",
            "prompt": (
                "Why are records, immutable DTOs, and Optional useful in modern Java, and where "
                "can misuse of Optional hurt readability or performance?"
            ),
            "expected_concepts": [
                "immutable",
                "record",
                "optional",
                "null",
                "dto",
                "thread-safe",
            ],
            "rubric_points": [
                "Explain thread-safety and predictability of immutability",
                "Describe Optional as a return type vs field/parameter",
                "Cover clean exception and validation handling",
            ],
        },
    ],
    InterviewDomain.DSA.value: [
        {
            "topic": "Graphs & Shortest Path",
            "prompt": (
                "Given a weighted directed graph with non-negative edge weights, how would you "
                "find the shortest path between two nodes? Analyze time and space complexity."
            ),
            "expected_concepts": [
                "dijkstra",
                "priority queue",
                "heap",
                "complexity",
                "o(",
                "visited",
            ],
            "rubric_points": [
                "Identify Dijkstra's algorithm with a min-heap",
                "State O((V + E) log V) time and O(V + E) space",
                "Discuss edge cases like disconnected nodes or negative weights",
            ],
        },
        {
            "topic": "Sliding Window & Hashing",
            "prompt": (
                "How do you find the longest substring without repeating characters in linear "
                "time? Walk through your data structures and pointer invariants."
            ),
            "expected_concepts": [
                "sliding window",
                "hash",
                "two pointer",
                "o(n)",
                "index",
                "window",
            ],
            "rubric_points": [
                "Use a hash map/set to track last-seen character positions",
                "Maintain left/right window invariants",
                "Verify O(n) time and O(min(n, alphabet)) space",
            ],
        },
        {
            "topic": "Dynamic Programming",
            "prompt": (
                "Explain how you transition from a recursive solution to memoization and bottom-up "
                "dynamic programming, using a concrete problem like Coin Change or Knapsack."
            ),
            "expected_concepts": [
                "state",
                "transition",
                "memoization",
                "base case",
                "subproblem",
                "complexity",
            ],
            "rubric_points": [
                "Define DP state and recurrence relation clearly",
                "Identify overlapping subproblems and base cases",
                "Discuss space optimization opportunities",
            ],
        },
        {
            "topic": "Trees & Balanced Structures",
            "prompt": (
                "How would you validate whether a binary tree is a valid Binary Search Tree (BST), "
                "and what subtle bug occurs if you only compare a node with its immediate children?"
            ),
            "expected_concepts": [
                "bounds",
                "min",
                "max",
                "inorder",
                "recursion",
                "subtree",
            ],
            "rubric_points": [
                "Enforce ancestor min/max bounds across entire subtrees",
                "Explain inorder traversal monotonicity alternative",
                "Handle integer boundary or duplicate key edge cases",
            ],
        },
    ],
    InterviewDomain.ML.value: [
        {
            "topic": "Bias-Variance & Regularization",
            "prompt": (
                "How do you diagnose whether a machine learning model is suffering from high bias "
                "or high variance, and what concrete steps do you take for each?"
            ),
            "expected_concepts": [
                "overfitting",
                "underfitting",
                "regularization",
                "validation",
                "cross-validation",
                "features",
            ],
            "rubric_points": [
                "Compare training vs validation learning curves",
                "Apply L1/L2 regularization, dropout, or more data for variance",
                "Increase model capacity or feature richness for bias",
            ],
        },
        {
            "topic": "Evaluation Metrics & Imbalanced Data",
            "prompt": (
                "When training a classifier on a heavily imbalanced dataset (e.g., 1% positive "
                "class), why is accuracy misleading and which metrics and sampling strategies help?"
            ),
            "expected_concepts": [
                "precision",
                "recall",
                "f1",
                "pr-auc",
                "threshold",
                "class weight",
            ],
            "rubric_points": [
                "Explain precision-recall trade-off and PR-AUC vs ROC-AUC",
                "Mention class weighting, focal loss, or stratified sampling",
                "Tie decision threshold tuning to business cost",
            ],
        },
        {
            "topic": "LLM & RAG Architecture",
            "prompt": (
                "How would you design a Retrieval-Augmented Generation (RAG) pipeline to minimize "
                "hallucinations and evaluate retrieval and generation quality?"
            ),
            "expected_concepts": [
                "embedding",
                "chunking",
                "rerank",
                "grounding",
                "hallucination",
                "evaluation",
            ],
            "rubric_points": [
                "Cover chunking strategy, hybrid search, and reranking",
                "Enforce citation/grounding and prompt constraints",
                "Measure retrieval recall@k and faithfulness",
            ],
        },
        {
            "topic": "Production ML & Drift",
            "prompt": (
                "How do you monitor a deployed ML model for data drift and concept drift, and "
                "safely roll out a retrained model?"
            ),
            "expected_concepts": [
                "drift",
                "monitoring",
                "canary",
                "shadow",
                "latency",
                "feedback",
            ],
            "rubric_points": [
                "Track feature distributions and prediction drift",
                "Use shadow deployments or canary rollouts",
                "Establish rollback triggers and ground-truth loops",
            ],
        },
    ],
    InterviewDomain.SYSTEM_DESIGN.value: [
        {
            "topic": "Scalable URL Shortener / High-Read Service",
            "prompt": (
                "Design a high-throughput URL shortener or read-heavy API serving 50k RPS. "
                "Cover data modeling, caching, partitioning, and hot-key mitigation."
            ),
            "expected_concepts": [
                "cache",
                "redis",
                "partition",
                "shard",
                "rate limit",
                "database",
            ],
            "rubric_points": [
                "Estimate read/write QPS and storage requirements",
                "Design caching layer and eviction/TTL strategy",
                "Address database sharding, uniqueness, and hot keys",
            ],
        },
        {
            "topic": "Event-Driven Notification & Queueing",
            "prompt": (
                "Design an asynchronous notification and job-processing system that guarantees "
                "at-least-once delivery without overwhelming downstream providers."
            ),
            "expected_concepts": [
                "queue",
                "idempotency",
                "retry",
                "dead letter",
                "backoff",
                "worker",
            ],
            "rubric_points": [
                "Use message queues with worker pools and backpressure",
                "Ensure idempotency keys to handle duplicate deliveries",
                "Include exponential backoff and dead-letter queues",
            ],
        },
        {
            "topic": "Consistency, Availability & Caching",
            "prompt": (
                "Explain cache-aside vs write-through caching strategies and how you prevent "
                "cache stampedes and stale reads in distributed systems."
            ),
            "expected_concepts": [
                "cache-aside",
                "invalidation",
                "ttl",
                "stampede",
                "consistency",
                "lock",
            ],
            "rubric_points": [
                "Compare cache-aside, write-through, and write-behind",
                "Address thundering herd / stampede via locking or jitter",
                "Discuss eventual consistency trade-offs",
            ],
        },
        {
            "topic": "Observability & Reliability",
            "prompt": (
                "How do you design circuit breakers, graceful degradation, and multi-region "
                "failover for a customer-facing platform?"
            ),
            "expected_concepts": [
                "circuit breaker",
                "timeout",
                "failover",
                "sla",
                "replication",
                "health check",
            ],
            "rubric_points": [
                "Set strict timeouts and circuit breakers for dependencies",
                "Define fallback/degraded user experiences",
                "Cover replication lag and health-check-driven routing",
            ],
        },
    ],
    InterviewDomain.DATA_ENGINEERING.value: [
        {
            "topic": "Batch & Streaming Pipelines",
            "prompt": (
                "Compare batch vs streaming ETL architectures and explain how you handle late-"
                "arriving events and watermarking in a pipeline."
            ),
            "expected_concepts": [
                "watermark",
                "late",
                "idempotent",
                "kafka",
                "spark",
                "window",
            ],
            "rubric_points": [
                "Contrast latency, cost, and complexity of batch vs streaming",
                "Explain event-time vs processing-time and watermarks",
                "Ensure idempotent sinks for reprocessing",
            ],
        },
        {
            "topic": "Data Warehouse Modeling & Partitioning",
            "prompt": (
                "How do you design partitioning, clustering, and slowly changing dimensions (SCD) "
                "in an analytical warehouse to keep query costs predictable?"
            ),
            "expected_concepts": [
                "partition",
                "clustering",
                "scd",
                "star schema",
                "parquet",
                "scan",
            ],
            "rubric_points": [
                "Use date/key partitioning and clustering to prune scans",
                "Explain SCD Type 1 vs Type 2 trade-offs",
                "Choose columnar formats like Parquet/Iceberg",
            ],
        },
        {
            "topic": "Data Quality & Lineage",
            "prompt": (
                "How do you enforce schema evolution, automated data quality checks, and "
                "backfills without corrupting downstream dashboards?"
            ),
            "expected_concepts": [
                "schema",
                "contract",
                "quality",
                "backfill",
                "lineage",
                "test",
            ],
            "rubric_points": [
                "Validate schemas and null/uniqueness invariants",
                "Use staging/wap (write-audit-publish) patterns",
                "Support deterministic, partitioned backfills",
            ],
        },
        {
            "topic": "SQL & Query Optimization",
            "prompt": (
                "Walk through how you diagnose and optimize a slow analytical SQL query involving "
                "large joins and window functions."
            ),
            "expected_concepts": [
                "explain",
                "index",
                "join",
                "skew",
                "filter",
                "window",
            ],
            "rubric_points": [
                "Inspect query execution plan for full scans and shuffles",
                "Push down predicates and handle data skew",
                "Pre-aggregate or broadcast small dimension tables",
            ],
        },
    ],
    InterviewDomain.BEHAVIORAL.value: [
        {
            "topic": "Technical Conflict & Alignment",
            "prompt": (
                "Tell me about a time you disagreed with a teammate or stakeholder on a technical "
                "approach. How did you resolve it and what was the outcome?"
            ),
            "expected_concepts": [
                "situation",
                "trade-off",
                "data",
                "team",
                "outcome",
                "aligned",
            ],
            "rubric_points": [
                "Use clear Situation-Task-Action-Result (STAR) structure",
                "Show empathy, data-driven reasoning, and compromise",
                "Quantify or clearly state the final impact",
            ],
        },
        {
            "topic": "Production Incident & Ownership",
            "prompt": (
                "Describe a high-pressure production bug or outage you owned. How did you triage "
                "it, communicate with stakeholders, and prevent recurrence?"
            ),
            "expected_concepts": [
                "root cause",
                "triage",
                "mitigate",
                "postmortem",
                "monitor",
                "prevent",
            ],
            "rubric_points": [
                "Prioritize mitigation before deep root-cause analysis",
                "Communicate clearly during the incident",
                "Implement blameless postmortem action items",
            ],
        },
        {
            "topic": "Ambiguity & Delivery Under Constraints",
            "prompt": (
                "Share an example of a project with ambiguous requirements or tight deadlines. "
                "How did you scope, prioritize, and deliver value?"
            ),
            "expected_concepts": [
                "scope",
                "prioritize",
                "stakeholder",
                "milestone",
                "trade-off",
                "delivered",
            ],
            "rubric_points": [
                "Clarify success criteria and MVP boundaries",
                "Communicate trade-offs early to stakeholders",
                "Reflect on measurable results and learnings",
            ],
        },
        {
            "topic": "Mentorship & Cross-Team Impact",
            "prompt": (
                "Tell me about a time you helped elevate your team's engineering practices or "
                "mentored another engineer through a challenging problem."
            ),
            "expected_concepts": [
                "mentor",
                "feedback",
                "review",
                "team",
                "impact",
                "improved",
            ],
            "rubric_points": [
                "Demonstrate coaching rather than just taking over",
                "Show measurable team or quality improvement",
                "Highlight collaboration across functions",
            ],
        },
    ],
}


def _resolve_difficulty(
    requested: str | None, job: JobPosting | None, profile: CandidateProfile | None
) -> str:
    if requested in {"entry", "mid", "senior", "lead"}:
        return requested
    if job and job.experience_level in {"entry", "mid", "senior", "lead"}:
        return job.experience_level
    if profile and profile.experience_level in {"entry", "mid", "senior", "lead"}:
        return profile.experience_level
    return "mid"


def generate_interview_questions(
    *,
    domain: str,
    job: JobPosting | None = None,
    profile: CandidateProfile | None = None,
    difficulty: str | None = None,
    count: int = 3,
) -> tuple[str, list[dict]]:
    """Generate dynamic, context-aware interview questions for a domain and job/profile."""
    resolved_difficulty = _resolve_difficulty(difficulty, job, profile)
    bank = _DOMAIN_QUESTION_BANK.get(domain, _DOMAIN_QUESTION_BANK[InterviewDomain.PYTHON.value])
    selected = bank[: max(1, min(count, len(bank)))]

    job_skills: list[str] = []
    if job and job.requirements:
        job_skills = [str(s).strip() for s in job.requirements if str(s).strip()][:4]

    profile_skills: list[str] = []
    if profile and profile.technical_skills:
        profile_skills = [str(s).strip() for s in profile.technical_skills if str(s).strip()][:4]

    questions: list[dict] = []
    for idx, item in enumerate(selected, start=1):
        prompt = item["prompt"]
        expected = list(item["expected_concepts"])

        if idx == 1 and job is not None:
            skills_clause = (
                f" (focusing on {', '.join(job_skills[:3])})" if job_skills else ""
            )
            prompt = (
                f"In the context of the {job.job_title} role at {job.company}"
                f"{skills_clause}: {prompt}"
            )
            for skill in job_skills[:2]:
                normalized = skill.lower()
                if normalized not in expected:
                    expected.append(normalized)
        elif idx == 2 and profile_skills:
            prompt = (
                f"Drawing on your background with {', '.join(profile_skills[:2])}: {prompt}"
            )

        if resolved_difficulty in {"senior", "lead"} and idx == len(selected):
            prompt += " Include architectural trade-offs and operational considerations at scale."

        questions.append(
            {
                "id": f"q{idx}",
                "order": idx,
                "prompt": prompt,
                "topic": item["topic"],
                "expected_concepts": expected,
                "rubric_points": list(item["rubric_points"]),
            }
        )

    return resolved_difficulty, questions


def evaluate_interview_responses(
    *,
    domain: str,
    questions: list[dict],
    responses: list[dict],
    job: JobPosting | None = None,
) -> dict:
    """Evaluate candidate responses and produce scores, strengths, gaps, and suggestions."""
    response_by_qid = {r["question_id"]: r for r in responses}
    question_evaluations: list[dict] = []
    all_gaps: list[str] = []
    all_suggestions: list[str] = []
    total_score = 0

    for q in questions:
        qid = q["id"]
        resp = response_by_qid.get(qid)
        answer_text = (resp.get("answer_text") or "").strip() if resp else ""
        answer_lower = answer_text.lower()
        words = [w for w in answer_text.split() if w]
        word_count = len(words)

        expected_concepts: list[str] = q.get("expected_concepts") or []
        matched_concepts = [c for c in expected_concepts if c.lower() in answer_lower]
        missing_concepts = [c for c in expected_concepts if c.lower() not in answer_lower]

        if not answer_text:
            score = 0
            strengths = []
            gaps = [f"No response submitted for {q['topic']}."]
            suggestion = (
                f"Provide a structured answer covering {', '.join(expected_concepts[:3])}."
            )
        else:
            concept_ratio = (
                len(matched_concepts) / len(expected_concepts) if expected_concepts else 0.5
            )
            concept_points = round(concept_ratio * 55)

            if word_count >= 50:
                depth_points = 30
            elif word_count >= 25:
                depth_points = 22
            elif word_count >= 10:
                depth_points = 14
            else:
                depth_points = 6

            structure_markers = [
                "because",
                "for example",
                "trade-off",
                "tradeoff",
                "result",
                "latency",
                "scale",
                "o(",
                "metric",
                "impact",
            ]
            has_structure = any(marker in answer_lower for marker in structure_markers)
            structure_points = 15 if has_structure else 7

            score = max(15, min(100, concept_points + depth_points + structure_points))

            strengths = []
            if matched_concepts:
                concepts_str = ", ".join(matched_concepts[:4])
                strengths.append(
                    f"Demonstrated understanding of key concepts: {concepts_str}."
                )
            if word_count >= 25:
                strengths.append("Provided sufficient detail and context in the explanation.")
            if has_structure:
                strengths.append("Included concrete reasoning, trade-offs, or measurable outcomes.")
            if not strengths:
                strengths.append("Attempted the core question directly.")

            gaps = []
            if missing_concepts:
                gaps.append(
                    f"Missing or under-explained concepts: {', '.join(missing_concepts[:3])}."
                )
            if word_count < 25:
                gaps.append("Response is brief; expand with concrete implementation details.")
            if not has_structure:
                gaps.append(
                    "Add specific examples, complexity/scale metrics, or trade-off analysis."
                )

            if missing_concepts:
                suggestion = (
                    f"Strengthen your {q['topic']} answer by explicitly addressing "
                    f"{', '.join(missing_concepts[:3])} and walking through a real-world trade-off."
                )
            else:
                suggestion = (
                    f"Strong coverage of {q['topic']}; to reach top-tier calibration, quantify "
                    "latency, reliability, or business impact."
                )

        total_score += score
        all_gaps.extend(gaps)
        all_suggestions.append(suggestion)
        question_evaluations.append(
            {
                "question_id": qid,
                "score": score,
                "strengths": strengths,
                "gaps": gaps,
                "suggestion": suggestion,
            }
        )

    overall_score = round(total_score / len(questions)) if questions else 0

    role_context = f" for {job.job_title} at {job.company}" if job else ""
    if overall_score >= 80:
        band = "Strong readiness"
    elif overall_score >= 60:
        band = "Solid foundation with targeted gaps"
    else:
        band = "Needs focused practice"

    feedback_summary = (
        f"{band} in {domain}{role_context} (Overall Score: {overall_score}/100). "
        f"Evaluated {len(questions)} interview question(s) across concept accuracy, depth, "
        "and structured reasoning."
    )

    deduped_suggestions: list[str] = []
    for item in all_suggestions:
        if item not in deduped_suggestions:
            deduped_suggestions.append(item)

    return {
        "overall_score": overall_score,
        "feedback_summary": feedback_summary,
        "improvement_suggestions": deduped_suggestions[:5],
        "question_evaluations": question_evaluations,
    }
