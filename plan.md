# GrocerOS - Development Plan

> **Project Vision**
>
> Build a modern, multi-tenant Grocery Store Management System as a Progressive Web App (PWA) that will initially power my father's grocery store and later become the foundation for WhatsApp ordering, AI features, and SaaS for multiple grocery stores.

---

# Project Goals

## Version 1 (MVP)

The software should completely replace manual inventory and billing.

Core modules:

- Authentication
- Products
- Inventory
- Suppliers
- Purchases
- Billing (POS)
- Dashboard

---

## Future Versions

- WhatsApp Ordering
- Home Delivery
- Customer Management
- Analytics
- AI Recommendations
- OCR Shopping Lists
- Voice Orders
- Multi-store SaaS

---

# Technical Stack

## Frontend

- React
- TypeScript
- Vite
- Tailwind CSS
- Progressive Web App (PWA)

## Backend

- FastAPI
- SQLAlchemy 2.0
- PostgreSQL
- Alembic
- JWT Authentication

## Deployment

- Docker
- Nginx
- Ubuntu VPS

---

# System Architecture

```
                React PWA
                     │
                     │
               FastAPI Backend
                     │
        ┌────────────┼────────────┐
        │            │            │
   Inventory     Billing      Purchases
        │            │            │
        └────────────┼────────────┘
                     │
                PostgreSQL
```

---

# Multi-Tenant Architecture

Every business entity belongs to a Store.

```
Store

├── Users
├── Categories
├── Units
├── Products
├── Inventory
├── Suppliers
├── Purchases
├── Sales
└── Inventory Transactions
```

Each table contains:

- store_id

This allows the software to support multiple grocery stores in the future without redesigning the database.

---

# Grocery Store Workflow

There are only three inventory-changing operations.

## Purchase

Supplier

↓

Products arrive

↓

Inventory increases

---

## Sale

Customer purchases

↓

Inventory decreases

↓

Invoice generated

---

## Stock Adjustment

Expired

Damaged

Lost

↓

Inventory adjusted

---

# Inventory Design

Inventory and Product are separate entities.

## Product

Stores information that rarely changes.

Example:

- Name
- SKU
- Barcode
- Purchase Price
- Selling Price
- Category

---

## Inventory

Stores current stock.

Example:

Rice

Current Stock = 125.500 kg

---

## Inventory Transaction

Stores every stock movement.

Example:

Purchase

+100 kg

Sale

-2.5 kg

Damage

-1 kg

---

# Product Types

Two product types are supported.

## Loose Products

Examples:

- Rice
- Sugar
- Wheat Flour
- Onion
- Tomato

Inventory stored as Decimal.

Example:

125.500 kg

---

## Packaged Products

Examples:

- Milk
- Soap
- Biscuit
- Oil Bottle

Inventory stored as Pieces.

Example:

40 pcs

---

# User Roles

Owner

- Full Access

Manager

- Inventory
- Purchases
- Reports

Cashier

- Billing
- Product Search

Cannot

- Delete Products
- Modify Inventory
- View Financial Reports

---

# Database Tables

## Core Tables

- stores
- users
- categories
- units
- products
- inventory
- suppliers
- purchases
- purchase_items
- sales
- sale_items
- inventory_transactions

Future tables:

- customers
- payments
- expenses
- whatsapp_orders
- deliveries

---

# Development Principles

## 1. Never duplicate data

Product information lives only in Product.

Inventory lives only in Inventory.

Stock history lives only in Inventory Transactions.

---

## 2. Inventory should never be edited directly

Every stock movement must go through a Stock Service.

Example:

```
Purchase

↓

increase_stock()

↓

Inventory Updated

↓

Inventory Transaction Created
```

---

## 3. Every stock movement is traceable

Allowed inventory operations:

- Purchase
- Sale
- Return
- Damage
- Adjustment

---

## 4. Everything belongs to a Store

Every business table contains:

- store_id

---

# Folder Structure

```
app/

    api/

    core/

    db/

    auth/

    models/

    schemas/

    repositories/

    services/

    inventory/

    billing/

    purchase/

    supplier/

    dashboard/

    utils/
```

---

# Sprint Roadmap

# Sprint 0

## Product Design

Deliverables

- Requirements
- User Stories
- Database Design
- ER Diagram
- API Contracts
- UI Wireframes

No coding.

---

# Sprint 1

## Project Foundation

Tasks

- FastAPI Project
- PostgreSQL
- SQLAlchemy
- Alembic
- Authentication
- Base Entity

Models

- Store
- User
- Category
- Unit

---

# Sprint 2

## Product Module

Models

- Product
- Inventory

Features

- Product CRUD
- Categories
- Units
- Barcode
- SKU
- Low Stock

---

# Sprint 3

## Purchase Module

Models

- Supplier
- Purchase
- Purchase Item

Features

- Purchase Entry
- Supplier Management
- Automatic Inventory Increase

---

# Sprint 4

## Billing Module

Models

- Sale
- Sale Item

Features

- POS
- Barcode Billing
- Search Billing
- Automatic Inventory Reduction
- Invoice Generation

---

# Sprint 5

## Dashboard

Features

- Today's Sales
- Today's Purchases
- Stock Value
- Low Stock Alerts
- Top Selling Products

---

# Sprint 6

## WhatsApp Integration

Features

- WhatsApp Catalog
- Cart
- Checkout
- Order Management
- Delivery Tracking

---

# Sprint 7

## AI Features

Features

- OCR Shopping Lists
- Voice Orders
- Product Recommendation
- Demand Forecasting
- Business Insights

---

# Coding Standards

- Clean Architecture
- Repository Pattern
- Service Layer
- Dependency Injection
- Type Hints
- Async SQLAlchemy
- Pydantic v2
- Alembic Migrations

---

# Long-Term Vision

GrocerOS should eventually become a complete operating system for local grocery stores.

Features planned:

- Multi-store SaaS
- WhatsApp Commerce
- AI Inventory Forecasting
- Delivery Management
- Loyalty Program
- Customer Analytics
- Vendor Analytics
- Mobile App
- Staff Management

---

# Success Criteria

The MVP is successful when:

- My father can manage products.
- Inventory updates automatically.
- Purchases increase stock.
- Sales decrease stock.
- Bills are generated from the software.
- Daily sales can be tracked.
- Low stock products are identified.
- The shop can run entirely without manual registers.

Only after achieving this will new features like WhatsApp ordering and AI be added.