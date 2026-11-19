Give me three of the most commonly accepted definitions of "business rule" as it applies to enterprise software.

There are three particularly influential definitions of **business rule** in the context of enterprise information systems. They come from the Business Rules Group, the Object Management Group (OMG), and the International Institute of Business Analysis (IIBA).

Although they differ somewhat in emphasis, they are complementary.

## **1. Business Rules Group (BRG)**

BUSINESS RULES APPROACH · FOUNDATIONAL DEFINITION

> A business rule is a statement that defines or constrains some aspect of the business.

The BRG elaborates that a business rule must be one of three things:

- **Structural assertion:** A statement about business concepts, facts, or relationships.
- **Action assertion:** A constraint governing what activities or actions are permitted or required.
- **Derivation:** A statement specifying how knowledge or facts can be derived from other facts.

An important qualification is that a business rule is *atomic*: it cannot be decomposed into more detailed business rules without losing meaningful information.

**Example:**

- Every purchase order must identify exactly one supplier.
- An order exceeding $50,000 requires executive approval.
- A customer's credit exposure is the sum of all outstanding invoices.

Source: [Business Rules Group – Defining Business Rules (3rd edition)](https://www.businessrulesgroup.org/first_paper/BRG-whatisBR_3ed.pdf?utm_source=chatgpt.com).

## **2. Object Management Group (OMG) – SBVR**

FORMAL SEMANTICS · OMG STANDARD

The OMG's *Semantics of Business Vocabulary and Business Rules* (SBVR) specification defines a business rule as:

> A rule that is practicable and that is under business jurisdiction.

This is a particularly interesting definition because it establishes two important criteria:

1. **Practicable:** The rule can actually be followed, enforced, or applied.
2. **Under business jurisdiction:** The organization has the authority to establish, change, or discard the rule.

For example, a company can establish a rule that all purchase orders above $50,000 require executive approval. It cannot change the laws of physics or unilaterally change government regulations.

SBVR also distinguishes two fundamental categories:

- **Behavioral rules:** Obligations or prohibitions governing business conduct.
- **Definitional rules:** Statements establishing what must necessarily be true about something, providing a basis for inference.

**Example:**

- Behavioral: An invoice must not be paid unless it has been approved.
- Definitional: A customer is considered delinquent if an invoice remains unpaid more than 90 days after its due date.

Source: [OMG – SBVR 1.4 specification](https://www.omg.org/spec/SBVR/1.4/PDF/changebar?utm_source=chatgpt.com). The current published specification is [SBVR 1.5](https://www.omg.org/spec/SBVR/?utm_source=chatgpt.com).

## **3. International Institute of Business Analysis (IIBA)**

BUSINESS ANALYSIS · BABOK GUIDE

The IIBA's BABOK Guide defines a business rule as:

> A specific, practicable, testable directive that is under the control of the business and that serves as a criterion for guiding behaviour, shaping judgments, or making decisions.

This definition is particularly relevant to enterprise software because it emphasizes that business rules should be:

- **Specific:** Expressed sufficiently precisely to be understood.
- **Practicable:** Capable of being applied.
- **Testable:** Possible to evaluate against actual or proposed business situations.
- **Business-controlled:** Owned and governed by the business rather than being merely an implementation decision made by IT.

**Example:**

A customer may not have more than three simultaneously active credit facilities.

This is a rule that can be expressed, tested, implemented in software, and changed by the business without necessarily changing the underlying software architecture.

Source: [IIBA – BABOK Guide Glossary](https://www.iiba.org/career-resources/a-business-analysis-professionals-foundation-for-success/babok/glossary/?utm_source=chatgpt.com).

## **Comparison**

| Dimension                     | BRG          | OMG SBVR     | IIBA         |
| ----------------------------- | ------------ | ------------ | ------------ |
| Defines business structure    | Yes          | Yes          | Implicit     |
| Constrains business activity  | Yes          | Yes          | Yes          |
| Supports derivation/inference | Explicitly   | Explicitly   | Not explicit |
| Must be practicable           | Implicit     | Explicit     | Explicit     |
| Must be testable              | Not explicit | Not explicit | Explicit     |
| Business ownership/control    | Implicit     | Explicit     | Explicit     |
| Atomicity                     | Explicit     | Not central  | Not central  |

## **My recommendation for enterprise software**

I would actually combine the three perspectives into the following working definition:

**A business rule is an atomic, practicable, and testable statement that defines or constrains some aspect of an organization's business structure, operations, or decision-making, and whose authority ultimately resides with the business.**

I think this formulation has several advantages:

1. It distinguishes business rules from software implementation logic. A rule exists independently of the software that happens to enforce it.
2. It encompasses both structural rules (what is true or must be true) and behavioral rules (what must or must not happen).
3. It makes business ownership explicit. IT may implement a rule, but it does not necessarily own the rule.
4. It provides a reasonable basis for representing rules formally, testing them, and managing their lifecycle.

One distinction I would emphasize in designing enterprise information systems is that **business rules are not necessarily executable software rules**. Some can be enforced through database constraints, some through validation logic, some through workflow engines, and others through human procedures.

This separation between the conceptual business rule and its technological implementation is one of the central ideas of the Business Rules Approach.