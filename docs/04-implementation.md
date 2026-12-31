# 04 · Implementation

[03 · Installation and configuration](03-installation-and-configuration.md) · [Repository overview](../README.md)

Suppose you're debugging a call to `pod_evidence`. You pass `orders` as the workload and get a validation error. A colleague tries exactly the same call and gets `Unknown tool: pod_evidence`. How can both results be correct?

The first server started in the **configuration** scenario. It recognized the tool and checked its arguments. The second started with the **infrastructure** scenario, where the tool was never registered. Changing the workload to `demo-dev/orders` fixes only the first call.

This chapter follows those two decisions through the Python code, then looks at how the client checks the evidence it receives.

## What runs before the first request

There are two files called `server.py`. Start with the [launcher in the repository root](../server.py). Its entire job fits into three lines of Python.

```python
from fastui_mcp.server import server

if __name__ == "__main__":
    server.run(transport="stdio")
```

The important work happens during the import. Python loads [fastui_mcp/server.py](../fastui_mcp/server.py), which reads the validated settings from [config.py](../fastui_mcp/config.py), creates a `FastMCP` instance and defines the functions. At the bottom of the module, the following code determines what the client will be able to call.

```python
if FASTUI_MODE != "demo":
    raise RuntimeError("Live MCP access is disabled")

tools_by_scenario = {
    "configuration": (pod_evidence, rollout_diff),
    "infrastructure": (get_pod_health, get_warning_events),
}

for tool in tools_by_scenario[FASTUI_SCENARIO]:
    server.add_tool(tool)
```

The tuples hold function references. Writing `get_pod_health` stores the function for later. Writing `get_pod_health()` would read the snapshot immediately and give the registration loop a dictionary.

We originally put `@server.tool()` above each function. That registered all four tools as Python loaded the module. Moving registration into one loop lets us choose the pair at startup. The helpers `check` and `demo_report` stay ordinary Python functions because neither appears in the mapping.

## Following a request through validation

The configuration tools each accept one argument. Here is the declaration of `pod_evidence`, with the long evidence string omitted.

```python
def pod_evidence(workload: Literal["demo-dev/orders"]) -> str:
    """
    Retrieving synthetic crash evidence for demo-dev/orders.

    :param workload: Use demo-dev/orders, including the namespace.
    :return: Restart count, exit code and startup error.
    """
    check(workload=workload)
    ...
```

The docstring tells a caller what to supply. FastMCP uses the type annotation to describe the input in the discovery response and validate it at call time. In the generated schema, `workload` is required and its `const` value is `demo-dev/orders`.

There is a subtle difference between calling this function from Python and calling it over MCP. Python itself does not enforce `Literal` at runtime. A direct Python call with `"orders"` enters the function and reaches `check()`. The same input sent through FastMCP fails validation before the function body runs.

| Call path | Input | Where it stops | What the caller sees |
|---|---|---|---|
| Infrastructure MCP session | `orders` | Tool lookup | `Unknown tool: pod_evidence` |
| Configuration MCP session | `orders` | Argument validation | An error containing `type=literal_error` |
| Direct Python call | `orders` | `check()` | `ValueError("Outside demo scope")` |
| Configuration MCP session | `demo-dev/orders` | Function completes | Evidence E1 |

This distinction broke our original negative test. We had asserted that a rejected call contained the phrase `Outside demo scope`. Once we introduced `Literal`, the test failed even though the server still rejected the workload. Reading the error returned by the tool revealed which check had run first.

## How the two scenarios produce evidence

### Configuration · Comparing revisions

The configuration scenario keeps the startup failure and deployment change separate. `pod_evidence` supplies the previous container error. `rollout_diff` calculates which variable names disappeared and which appeared.

```python
before, after = {"DB_HOST", "PORT"}, {"DATABASE_HOST", "PORT"}
```

| Expression | Result | Meaning |
|---|---|---|
| `sorted(before - after)` | `['DB_HOST']` | Present only in revision 41 |
| `sorted(after - before)` | `['DATABASE_HOST']` | Present only in revision 42 |

Sorting keeps the evidence stable if we add more names later. The unchanged `PORT` appears in neither list. The function also reports that the image changed. A set difference can show that two names changed, but it cannot tell us whether someone intended a rename or which name the new image expects.

### Infrastructure · Reading a snapshot

The infrastructure tools share one helper. Each passes a fixed section name, either `"health"` or `"warnings"`.

```python
demo_file = Path(__file__).parent / "fixtures" / "demo.json"
data = json.loads(demo_file.read_text(encoding="utf-8"))

return {
    "source": "synthetic",
    "namespace": data["namespace"],
    "timestamp": data["timestamp"],
    **data[section],
}
```

The path starts at the module containing the helper. Claude Desktop can therefore launch FastUI from a different working directory. The caller supplies neither a path nor a section name.

The helper reads [demo.json](../fastui_mcp/fixtures/demo.json) on each call. The timestamp comes from the file, so repeating the exercise tomorrow produces the same observation time. If you edit the fixture during an investigation, the two calls could read different versions. Keep it unchanged for the duration of a run.

The `**` expression copies the selected fields into the result. Since it appears last, a field inside the section would overwrite a matching top-level key. When extending the fixture, keep `source`, `namespace` and `timestamp` out of both sections.

## What the verifier actually checks

Run `python verify.py` from the repository root. The [launcher](../verify.py) starts an asynchronous event loop. The [test client](../tests/verify.py) then runs the scenarios sequentially, starting a fresh server process for each one.

```mermaid
flowchart TD
    Start["Start one demo scenario"] --> Discover["Discover registered tools"]
    Discover --> Compare{"Exact expected pair?"}
    Compare -->|No| Fail["Fail the verification"]
    Compare -->|Yes| Probe["Call each excluded tool"]
    Probe --> Rejected{"Both unknown?"}
    Rejected -->|No| Fail
    Rejected -->|Yes| Select{"Active scenario"}
    Select -->|configuration| Text["Check E1 and E2 text and reject prod/orders"]
    Select -->|infrastructure| Data["Check snapshot source, namespace and counts"]
    classDef action fill:#E0E7FF,stroke:#4F46E5,color:#1E1B4B
    classDef decision fill:#FEF3C7,stroke:#B45309,color:#78350F
    classDef check fill:#CCFBF1,stroke:#0F766E,color:#134E4A
    classDef error fill:#FFE4E6,stroke:#BE123C,color:#881337
    class Start,Discover,Probe action
    class Compare,Rejected,Select decision
    class Text,Data check
    class Fail error
```

The client deliberately keeps its own list of expected tools. If it imported the server’s mapping, an accidental change to that mapping could change both the implementation and the expected result in the same test.

For the excluded tools, the verifier goes one step further than discovery. It calls them by name with otherwise valid arguments. A malformed workload could produce an input error and hide a registration mistake. Requiring an unknown-tool error rules out that false positive.

### Text and structured results

The configuration tests look for specific evidence in `result.content[0].text`. For the infrastructure tools, the client reads `result.structuredContent` so it can compare numeric values directly. For example, the following excerpt from `verify_infrastructure` runs once for each tool.

```python
assert not result.isError, result.content
data = result.structuredContent

assert data is not None
assert data["source"] == "synthetic"
assert data["namespace"] == "demo-shop"
assert data[key] == expected
```

The return annotation `dict[str, object]` gives the client a structured object. With the [pinned SDK](../requirements.txt), its advertised schema permits additional properties and does not require specific field names. The assertions above check two fields that matter to the exercise, `not_ready_pods == 2` and `total_warning_records == 4`, in their respective responses. They do not validate every field in the fixture.

## A small exercise for the next maintainer

The report distinguishes **four warning records** from **three affected resources**. Could someone accidentally count the same pod twice and still pass the infrastructure test? Yes. The current MCP check only verifies the warning record total.

To cover the second figure, add this tuple to the table of cases in `verify_infrastructure` and run `python verify.py` again.

```python
("get_warning_events", "distinct_affected_resources", 3),
```

That checks what the demo server returns. To see how the live collector handles the same problem, open [test_warning_counts](../tests/test_collectors.py). It feeds two warning records with the same resource UID into the collector and expects one distinct pod. Run it with `python -m unittest discover -s tests`. The test uses simulated Kubernetes objects, so it works without a cluster.

Those two checks answer different maintenance questions. One protects the incident that colleagues see in the demo. The other protects the calculation an engineer relies on when inspecting a live namespace.
