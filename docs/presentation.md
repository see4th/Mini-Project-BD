# Academic report outline and live demonstration

## Suggested eight-page report

1. **Abstract and problem.** Ask whether managers can obtain reproducible ERP answers in plain language. Define LLM, ERP and BI with a short stock example.
2. **Background.** Compare manual dashboards, unrestricted text-to-SQL and predefined analytics tools. Review relevant literature and cite the papers actually used.
3. **Architecture.** Include the flow diagram, show the access boundary and explain why the model never writes SQL.
4. **Data.** Include the relational diagram, synthetic generation assumptions, key constraints and import rejection examples.
5. **Analytics.** Work through the known $100 sale example from evaluation.md. Contrast recognized profit and unpaid invoices. Include a distribution chart.
6. **Assistant.** Discuss the two function calls, prompt constraints, offline routing and the consequences of a wrong topic selection.
7. **Evaluation.** Report observed tests, screenshots and limitations separately from future provider experiments. Compare assistant output to the dashboard for identical dates.
8. **Discussion and conclusion.** Explain data privacy, synthetic bias, operational risks, future validation with real stakeholders and references.

## Six-minute demo

**Presenter A · first three minutes**

1. Start on Overview, January–December 2025. Explain that a sale, a payment and a profit are different. Identify revenue and net profit.
2. Show the regional chart in Sales. Open Finance and subtract $4,327,807 cost of sales and $2,094,000 operating expenses from $7,155,462 revenue to obtain $733,655.
3. Find the Conference hub in Inventory. Its 44 units are below 72. Check open purchases before proposing an order. Open People to show how 25 employees differ from 20 active employees.

**Presenter B · final three minutes**

1. State the active assistant mode. Ask “Compare sales between regions” and cross-check Sales. Ask “Recommend actions to improve profitability.” Discuss USB dock margins.
2. Show why a write request is blocked. Use the architecture diagram to explain the difference between choosing an analysis and computing its numbers.
3. Download an Executive PDF and monthly CSV. Preview an expense template. Explain how duplicate IDs are rejected. Keep the demo baseline unchanged by leaving confirmation untouched.

If a live model is unavailable, demonstrate the labeled local mode and describe the provider contract separately. Do not present offline answers as model outputs.
