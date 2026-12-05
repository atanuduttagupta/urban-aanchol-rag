# Urban Aanchol --- Identity, Session and Audit Architecture

**Document status:** Architecture proposal for review\
**Scope:** Identity, authentication, authorization, sessions, execution
context and auditability\
**Database:** PostgreSQL\
**Backend:** FastAPI\
**Next migration number:** `031` (proposed; not created)

------------------------------------------------------------------------

## 1. Purpose and scope

Urban Aanchol is evolving from a product catalogue and RAG chatbot into
a secure website and business-operations platform. It will support
customers, the boutique owner, APIs, the chatbot and controlled AI
agents.

This document proposes how the system identifies who initiates an
action, which technical identity executes it, which session or request
context is involved, and how important changes are recorded.

This is a design proposal only. It does **not** authorize database
migrations, dependency installation, API exposure or application-code
changes.

## 2. Design principles

1.  **Security by default:** sensitive operations require authentication
    and authorization.
2.  **Separate business identity from login identity:** a customer
    record is not the same as an application login account.
3.  **Separate initiating actor from executing identity:** a buyer may
    initiate an action executed by a chatbot or backend service.
4.  **Session-aware operations:** authenticated human activity is
    associated with a session; guest and service activity have
    appropriate contexts.
5.  **Server-controlled audit context:** clients cannot choose audit
    actors, execution identities, roles or session IDs in ordinary
    request bodies.
6.  **Transactionally consistent audit:** a business change and its
    audit event commit or roll back together.
7.  **Least privilege:** users, services and agents receive only the
    permissions they need.
8.  **Guest checkout:** registration is not mandatory to place an order.
9.  **Portability:** use PostgreSQL, standard HTTP interfaces and
    portable Python libraries.
10. **Incremental delivery:** design the framework, then implement it in
    small, testable stages.

## 3. Identity concepts

  ----------------------------------------------------------------------------
  Concept                 Meaning                      Example
  ----------------------- ---------------------------- -----------------------
  Business customer       Person or organization       Guest placing a saree
                          associated with a sale       order

  Application user        Registered identity that can Owner, buyer, chatbot
                          authenticate or represent a  service
                          service

  Role                    Named collection of          `OWNER`, `BUYER`
                          permissions

  Permission              Specific allowed operation   `payments.verify`

  Initiating actor        Person or principal on whose Buyer asking chatbot to
                          behalf an action is          place an order
                          requested

  Executing identity      Authenticated                Chatbot service
                          application/service identity
                          performing the operation

  Session                 Bounded                      Owner browser session
                          interaction/authentication   or guest checkout
                          context                      session

  Request/correlation ID  Identifier tracing one API   Backend-generated UUID
                          request
  ----------------------------------------------------------------------------

These concepts are related but are not interchangeable.

### 3.1 Business customers and application users

-   `customers` remains the business customer master.
-   `app_users` is the authentication and authorization identity master.
-   Orders continue to reference `customers.customer_id`, not
    `app_users.user_id`.
-   A registered buyer may be linked to a customer record.
-   A guest customer may have a customer record without an application
    login.
-   A future optional `customers.user_id` foreign key may link a
    customer to an application user. If the business rule is one login
    per customer, the relationship should be unique.
-   Linking a newly registered user to an existing guest customer
    requires a verified process. Matching only an entered email address
    or phone number is insufficient.

The customer record remains the durable business identity used by orders
and business history. The login identity controls access to the website
and APIs.

### 3.2 User categories

Proposed categories:

-   **Owner/admin:** boutique owner and explicitly authorized
    administrative users.
-   **Buyer:** registered customer who can access their own permitted
    information.
-   **Service:** backend, chatbot, integration or machine identity.
-   **Other:** future identity category.

Guest visitors are not required to become permanent `app_users` merely
to browse or check out. Their activity can be represented by a guest
session and guest/anonymous actor context.

A category describes the kind of identity; it does not itself grant
permissions.

### 3.3 Service identities

-   APIs, chatbot components, background jobs and agents use registered
    service identities for protected operations.
-   Service identities do not share a human owner's login credentials.
-   Each service receives its own identity and narrowly scoped
    permissions.
-   Service credentials are revocable, rotatable and stored as secrets,
    never committed to Git or stored as plaintext in application tables.
-   For opaque tokens, store a secure hash and reveal the raw token only
    at creation time.
-   An agent does not gain permissions merely because it uses an LLM or
    has access to a tool.

## 4. Authentication and authorization

### 4.1 Authentication

Authentication establishes which application identity is making a
request. Authorization determines whether that identity may perform the
requested operation.

Proposed direction:

-   Human passwords are stored using a dedicated password-hashing
    algorithm such as **Argon2id**.
-   Passwords are never stored as plaintext or reversibly encrypted
    values.
-   Password reset and account recovery use a separate verified
    workflow.
-   Service-to-service authentication uses revocable service
    credentials/tokens, not human passwords.
-   Guest checkout uses a server-issued, high-entropy guest/session
    capability where continued access is needed.
-   Session and credential expiry, revocation, rate limiting and secure
    transport are designed before production exposure.

The exact authentication library, password parameters, token format and
recovery workflow remain implementation decisions. Select them after
reviewing maintained, compatible libraries and security guidance.

### 4.2 Role-based access control (RBAC)

Use a normalized RBAC model rather than hardcoding role names throughout
route handlers.

Proposed logical entities:

-   `app_roles`
-   `app_permissions`
-   `app_user_roles`
-   `app_role_permissions`

A user may have multiple roles simultaneously. Effective permissions are
derived from active role assignments and permissions attached to those
roles.

Potential initial roles (not yet finalized):

-   `OWNER`
-   `BUYER`
-   `CATALOGUE_MANAGER`
-   `ORDER_MANAGER`
-   `PAYMENT_VERIFIER`
-   `INVENTORY_MANAGER`
-   `SERVICE_CHATBOT`
-   `SERVICE_API`
-   `SERVICE_IMPORT`

Create only roles corresponding to actual responsibilities. A role does
not replace resource-level checks.

Example permission names:

-   `catalogue.read`, `catalogue.manage`
-   `customers.read_all`, `customers.manage`
-   `orders.create`, `orders.read_own`, `orders.read_all`,
    `orders.manage`
-   `payments.record`, `payments.verify`
-   `inventory.read`, `inventory.manage`
-   `knowledge.read`, `knowledge.manage`
-   `audit.read`

### 4.3 Resource-level authorization

Role checks alone are insufficient.

-   A buyer reads only their own permitted orders and related
    information.
-   Owner/staff access across customers requires explicit authorization.
-   A buyer cannot list, release or modify another customer's product
    holds.
-   Payment verification is restricted to authorized human roles. A
    chatbot must not mark payment verified based only on a customer
    statement, transaction reference or screenshot.
-   Audit history is restricted to explicitly authorized roles.
-   Guest order access uses a high-entropy, revocable capability rather
    than a sequential numeric order ID alone.
-   Every sensitive operation enforces authorization in the backend.
    Hiding a frontend button is not authorization.

## 5. Session management

### 5.1 Purpose

A session is a bounded interaction context. It associates activity with
a login or guest journey and supports expiry, revocation, investigation
and security controls.

### 5.2 Proposed session information

The logical session record may include:

-   Session ID (opaque UUID or equivalent)
-   User ID, nullable for guest sessions
-   Session type (human, guest, service, system or other)
-   Created/login timestamp
-   Last activity timestamp
-   Expiry timestamp
-   Revocation timestamp and reason
-   Authentication method
-   Login identifier used, where appropriate
-   IP address and user-agent information, subject to privacy and
    retention policy
-   Optional device/client metadata
-   Controlled extension attributes

Do not collect host, machine or device details indiscriminately. Capture
only what is useful for security, operations or support, and define
retention and access controls.

### 5.3 Related session records

Potential logical tables:

-   `app_sessions` for current session state and revocation.
-   `app_login_history` for append-oriented login successes, failures,
    logout and security events.

Session state and login history serve different purposes. A session row
may be updated for activity/revocation; login history records individual
events.

### 5.4 Session rules

-   Human sessions expire and can be revoked.
-   Logout revokes the relevant session.
-   Password reset or security events may revoke all or selected
    sessions.
-   Guest sessions are time-limited and use unguessable
    identifiers/capabilities.
-   Service sessions/credentials have their own expiry and revocation
    policy.
-   A client-supplied session ID is never proof of identity; the backend
    validates the session.
-   Session secrets are not written to ordinary logs.

Idle timeout, absolute lifetime and guest-session lifetime remain open
policy decisions.

## 6. Actor and execution context

Every protected write should have a trusted execution context.

### 6.1 Required logical context

-   `initiating_actor_id` or equivalent actor reference
-   `executed_by_user_id`
-   `session_id`, nullable where no session applies
-   `request_id` / correlation ID
-   Actor type/category
-   Optional reason or operation description

The initiating actor identifies the person/principal on whose behalf the
action is requested. The executing identity identifies the authenticated
application/service identity that performs the write.

  -------------------------------------------------------------------------
  Scenario          Initiating actor  Executing identity  Session
  ----------------- ----------------- ------------------- -----------------
  Owner updates a   Owner             Authenticated       Owner session
  product                             owner/backend
                                      execution identity,
                                      per final model

  Buyer places an   Buyer             Backend API service Buyer session
  order

  Guest places an   Guest actor       Backend API service Guest session
  order             context

  Buyer asks        Buyer             Chatbot/delegated   Buyer/chat
  chatbot to create                   backend service     session
  an order

  Scheduled         System/job actor  Catalogue import    Usually none
  catalogue import                    service

  Owner verifies    Owner             Backend API service Owner session
  payment
  -------------------------------------------------------------------------

The exact representation of an anonymous guest actor is an open schema
decision. Do not force every guest into a permanent `app_users` row
simply to populate an audit field.

### 6.2 Context propagation

-   Establish trusted context after authentication/session validation.
-   Pass it explicitly through service and repository boundaries.
-   Never derive it from arbitrary client request fields.
-   Use transaction-local PostgreSQL context where useful, set within
    the same transaction as DML.
-   Transaction-local values must not leak to later requests or pooled
    connections.
-   Functions opening their own transactions and functions participating
    in caller-owned transactions must follow a consistent context
    contract.
-   Background jobs and CLI imports provide explicit service/system
    context.

A database session variable is not an authentication mechanism. The
application validates actor and execution identity before establishing
database context.

## 7. Standard audit columns

For relevant mutable business tables, use a consistent structure:

  -----------------------------------------------------------------------
  Column                              Purpose
  ----------------------------------- -----------------------------------
  `created_at`                        Creation timestamp

  `created_by`                        Initiating actor for creation

  `created_executed_by`               Application/service identity that
                                      executed creation

  `created_session_id`                Session associated with creation,
                                      nullable where appropriate

  `updated_at`                        Latest update timestamp

  `updated_by`                        Initiating actor for latest update

  `updated_executed_by`               Application/service identity that
                                      executed latest update

  `updated_session_id`                Session associated with latest
                                      update, nullable where appropriate

  `attribute1`--`attribute5`          Reserved extension attributes with
                                      documented use/types
  -----------------------------------------------------------------------

Final SQL types and foreign-key strategy depend on the actor model,
especially guest actors. Do not create misleading foreign keys that
require every guest/system action to have a human `app_users` row.

### 7.1 Scope

Apply consistently to relevant business and knowledge data, subject to
table-by-table review:

-   Products and product attributes
-   Media assets and product-media relationships
-   Knowledge documents, chunks, entities and relationships
-   Customers
-   Product holds
-   Orders and order items
-   Shipments and shipment items
-   Payments and payment allocations
-   Future business-operational tables

Some technical or immutable tables may have a documented exception, such
as migration tracking, database sequences and selected
idempotency/control records. Exceptions must be deliberate. Not every
SQL object requires row-level audit columns.

### 7.2 Business timestamps

Business timestamps such as `payment_date`, `allocated_at`,
`shipment_date`, `dispatched_at` and `delivered_at` represent domain
events. Keep them distinct from `created_at` and `updated_at`.

Prefer timezone-aware PostgreSQL timestamps (`TIMESTAMPTZ`) for new
audit fields. Inspect existing column types before designing migrations.

### 7.3 Attribute columns

`attribute1`--`attribute5` are reserved extension fields, not a
substitute for proper relational design. Standardize their types and
usage convention. Never store passwords, tokens, payment secrets or
sensitive personal information in them.

## 8. Central audit history

### 8.1 Purpose

Standard audit columns show who created a record and who last updated
it. They do not preserve the complete change history. A separate
append-oriented `audit_log` is proposed.

### 8.2 Logical audit event

An event should capture, as appropriate:

-   Audit event ID and event timestamp
-   Entity/table name
-   Record primary key or stable record reference
-   Operation (`INSERT`, `UPDATE`, `DELETE`, or named business action)
-   Initiating actor reference and actor type
-   Executing user/service identity
-   Session ID, if applicable
-   Request/correlation ID
-   Before/after values or a carefully scoped change set
-   Reason/remarks where required
-   Optional metadata such as source channel or import batch ID

Do not record passwords, raw session tokens, service secrets, payment
credentials or unnecessary personal data. Avoid copying large embedding
vectors or binary media into audit payloads; record references and
relevant business-field changes instead.

### 8.3 Integrity and access

-   Audit events for critical business changes are written in the same
    transaction as the corresponding business change.
-   If the business transaction rolls back, its audit event rolls back
    too.
-   Ordinary application roles cannot update or delete audit events.
-   Audit read access is restricted.
-   Retention and backup policy is defined.
-   Record meaningful business actions as well as low-level row changes
    where useful.

Database triggers may provide consistent row-level capture;
application-level events provide business meaning and reason codes. The
final design must avoid duplicate or contradictory events. Trigger
implementation, event schema and payload format must be designed before
migrations.

## 9. Guest checkout

Guest checkout is required; registration is not mandatory for an order.

Proposed rules:

1.  Guest checkout captures the customer's name, mobile number and email
    address as required checkout information.
2.  Collection is not verification. Email/phone verification is a
    separate control and must not be inferred from user input.
3.  Guest checkout creates or resolves a business `customers` record
    without requiring an `app_users` login.
4.  Orders continue to reference `customers.customer_id`.
5.  Billing/shipping snapshots remain preserved on the order
    independently of later customer-profile changes.
6.  Guest access to order status uses a high-entropy, revocable access
    capability or a separately verified lookup process.
7.  Do not expose orders by sequential order ID alone.
8.  A guest may later register and link the login identity to the
    existing customer record only through a verified process.

The customer profile may retain nullable email for historical,
administrative or imported records. Enforce the stricter phone/email
requirement at the checkout boundary rather than prematurely changing
every customer-creation path.

## 10. API boundary and current application implications

The reviewed customer, inventory and order routes do not yet have an
authentication/authorization foundation. Treat them as development-stage
endpoints, not production-secure endpoints.

Proposed logical API boundaries:

  -----------------------------------------------------------------------
  API area                            Intended access
  ----------------------------------- -----------------------------------
  `/api/auth`                         Registration, login, logout,
                                      session and recovery

  `/api/checkout`                     Guest and registered-buyer
                                      checkout; server-resolved customer
                                      identity

  `/api/customers`                    Protected customer
                                      administration/profile operations

  `/api/orders`                       Owner/staff access and buyer-owned
                                      resource access

  `/api/inventory`                    Safe public availability reads;
                                      protected hold and stock operations

  `/api/agent`                        Narrowly scoped agent operations
                                      with service identity and explicit
                                      authorization
  -----------------------------------------------------------------------

These are logical boundaries, not instructions to create or rename
routes immediately.

Before production exposure:

-   Protect customer listing and profile administration.
-   Prevent buyers from reading other customers' orders.
-   Prevent public callers from listing/releasing arbitrary holds.
-   Do not trust client-supplied `customer_id` as proof of ownership.
-   Resolve customer identity from authenticated context or controlled
    guest checkout.
-   Keep audit fields, actor IDs, execution IDs, roles and session IDs
    out of ordinary client write schemas.
-   Enforce sensitive authorization checks in the backend.

## 11. Existing order, payment and inventory rules to preserve

Identity/audit work must not weaken these existing business rules:

-   A product hold can be converted into an order only when Active,
    linked to the same registered customer placing the order, and
    matching the exact product and quantity.
-   Hold conversion and order creation remain atomic.
-   Full verified payment is required before order
    confirmation/shipment.
-   Payment verification is manual by an authorized boutique operator.
-   Customer-supplied transaction references/screenshots are not proof
    of successful payment.
-   Multiple verified payments may collectively satisfy the order total;
    partial payment does not permit confirmation or shipment.
-   Prevent over-allocation and retain reversals as explicit records.
-   The 24-hour payment deadline does not automatically cancel an order
    or release a reservation; the owner decides manually.
-   Physical stock is deducted when a shipment is marked Dispatched.
-   Cancellation after dispatch must not automatically restore physical
    stock.
-   Dispatched, returned, failed or cancelled shipment quantities
    require explicit reconciliation.
-   Existing order/customer and order-item/product snapshots remain
    intact.

Audit context must propagate through the complete transaction for
operations that write multiple related records.

## 12. Existing schema integration strategy

The current database has migrations through
`030_create_order_idempotency.sql`. The next proposed migration number
is `031`.

-   Do not edit historical migrations `001`--`030` to retrofit
    identity/audit changes.
-   Preserve migration history and add sequential migrations.
-   Finalize the ER model, data dictionary, actor representation,
    foreign keys, nullability, delete behavior and indexes before
    writing migration `031`.
-   Define role/permission seed data, session expiry/revocation, audit
    payload and trigger/application responsibilities.
-   Decide how existing rows are backfilled and how legacy/system
    attribution is represented.
-   Review migration transaction behavior and test against a disposable
    database.
-   Confirm rollback/recovery expectations.

Existing records cannot be truthfully attributed to a human or service
if that information was never captured. Backfill with an explicit
legacy/system attribution convention; do not invent historical actors.

## 13. SCD and analytical history --- future scope

Operational audit history and analytical slowly changing dimensions
serve different purposes.

-   The operational schema remains the source of current business state.
-   `audit_log` records operational change events.
-   Future SCD Type 2 tables may preserve selected customer, product or
    other dimension versions for analytics and historical reporting.
-   Introduce SCD tables only when analytical requirements justify them.
-   PostgreSQL triggers may be considered for selected SCD tables after
    change semantics and backfill strategy are defined.
-   Do not duplicate every operational table into an archive by default.
-   The audit log is not a substitute for a well-designed analytical
    model.

SCD implementation is out of scope for the initial
identity/authentication milestone.

## 14. Proposed implementation sequence

### Phase A --- Architecture and data model

-   Approve this document.
-   Produce an ER diagram and data dictionary.
-   Finalize actor representation, including guest and system actors.
-   Finalize RBAC, session and audit event models.
-   Identify table-by-table audit scope and documented exceptions.

### Phase B --- Identity and authorization foundation

-   Add application users, roles, permissions and assignments.
-   Implement password hashing and human authentication.
-   Implement service identity credentials and revocation.
-   Implement permission and resource-ownership checks.
-   Add focused tests for authentication, authorization and privilege
    boundaries.

### Phase C --- Session management

-   Add session state and login history.
-   Implement session creation, validation, expiry, logout and
    revocation.
-   Add guest-session support.
-   Test session isolation and expiry.

### Phase D --- Audit framework

-   Define and propagate trusted actor/execution/session context.
-   Add standard audit columns to selected existing tables through
    sequential migrations.
-   Implement central audit history.
-   Ensure critical business changes and audit events are
    transactionally consistent.
-   Test rollback, actor attribution and audit immutability.

### Phase E --- Existing API integration

-   Secure customer, order and inventory routes.
-   Introduce the controlled checkout boundary.
-   Enforce buyer ownership checks and guest access capabilities.
-   Restrict payment verification and operational actions to authorized
    identities.
-   Review chatbot and future agent tool permissions.

Payment lifecycle, shipment lifecycle and other business workflows
should proceed only after relevant authentication, authorization and
audit foundations are ready.

## 15. Testing and security requirements

### Identity and authentication

-   Passwords are never stored or returned in plaintext.
-   Password verification succeeds/fails correctly.
-   Disabled/revoked users cannot authenticate.
-   Service credentials can be revoked and rotated.
-   Secrets are not written to logs.

### Authorization

-   A buyer can access permitted resources belonging to that buyer.
-   A buyer cannot access another buyer's orders, payments or holds.
-   A guest cannot access another guest's order using a
    guessed/sequential identifier.
-   Unauthorized callers cannot manage customers, verify payments or
    mutate inventory.
-   Multiple roles combine according to the documented permission model.
-   Agents cannot exceed their service identity's permissions.

### Sessions

-   Expired and revoked sessions are rejected.
-   Logout revokes the correct session.
-   Guest sessions do not become authenticated user sessions.
-   Session context does not leak across requests or database
    transactions.

### Audit

-   Creation/update columns have correct actor, execution identity and
    session context.
-   Multi-record operations record all required changes.
-   Business data and audit events commit or roll back together.
-   Ordinary application identities cannot modify/delete audit history.
-   Secrets and unnecessary sensitive information are excluded from
    audit payloads.
-   Legacy backfill attribution is explicit and honest.

### Business workflow regression

-   Existing order idempotency and inventory locking behavior remain
    correct.
-   Hold conversion remains atomic and enforces
    customer/product/quantity matching.
-   Payment and shipment safeguards remain enforced.
-   Existing snapshots and foreign-key constraints remain intact.

## 16. Confirmed decisions and open decisions

### Confirmed project decisions

-   Multiple roles per user are allowed.
-   APIs, chatbot components and agents use registered service
    identities.
-   Registered identities are represented in a central application-user
    table.
-   Human passwords use secure one-way hashing; plaintext and reversible
    password storage are prohibited.
-   Initiating actor, executing identity and session are distinct
    concepts.
-   Relevant tables use standard creation/update audit information and
    `attribute1`--`attribute5`, with documented technical exceptions.
-   Creation and update execution/session fields are separate.
-   Central audit history is separate from standard audit columns.
-   Guest checkout is supported without mandatory registration.
-   Guest checkout requires phone and email collection; collection is
    not verification.
-   Orders continue to reference business customer records.
-   SCD Type 2 history is a future analytical capability, not part of
    initial implementation.
-   Implementation is free-first, vendor-independent and incremental.

### Decisions to finalize before schema migration

1.  **Actor representation:** Should audit actor references point to
    `app_users`, a generalized principal table, or a combination that
    represents registered users, guests and system actors without
    permanent guest accounts?
2.  **Session relationship:** Which session types are persisted, and
    what are their expiry/retention policies?
3.  **Service credentials:** Opaque random tokens with hashed-at-rest
    storage are the proposed initial approach; confirm token lifecycle
    and rotation policy.
4.  **RBAC catalogue:** Confirm the initial roles and permissions needed
    for the first production release.
5.  **Audit payload:** Decide JSONB before/after representation,
    redaction rules, event naming and whether selected tables use
    triggers, application events or both.
6.  **Attribute columns:** Confirm data types and usage convention for
    `attribute1`--`attribute5`.
7.  **Legacy attribution:** Choose a clearly identified legacy/system
    actor convention for existing rows.
8.  **Privacy and retention:** Define retention periods for login
    history, IP/user-agent metadata, guest sessions and audit events.

No schema should be generated until these decisions have been reviewed.

## 17. Related project documents

-   [`architecture.md`](architecture.md) --- overall system
    architecture.
-   [`mvp.md`](mvp.md) --- MVP scope.
-   [`technology-principles.md`](technology-principles.md) ---
    technology and implementation principles.

------------------------------------------------------------------------

**Implementation status:** Proposal only. No database migration,
authentication dependency, API behavior or application code is changed
by this document.
