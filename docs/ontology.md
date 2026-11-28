<!-- 自動生成: `make diagram`（scripts/gen_ontology_doc.py）。手で編集しない -->
# 貿易請求書照合オントロジー（サンプル）

請求書・発注・B/L・契約・輸入申告を表すスキーマ。 generated/ 配下の OWL / SHACL / Pydantic はこのファイルから生成する（手編集禁止）。 ルールYAMLの項目名（invoice.total_amount など）はこのスキーマのスロット名を参照する。

元ファイル: `ontology/trade.yaml`

## クラス図

各クラスには、そのクラスで宣言した項目だけを載せる。親クラスの項目は継承（白抜き矢印）で引き継ぐ。

```mermaid
classDiagram
    class BillOfLading {
        +string[] containers
        +decimal gross_weight
        +decimal total_quantity
    }
    class ChargeAmount {
        +uriorcurie charge_type
        +decimal amount
    }
    class CommercialInvoice {
        +Incoterms incoterms
        +string country_of_origin
        +string product_category
    }
    class Contract {
        +uriorcurie supplier
        +Incoterms incoterms
        +ChargeAmount[] rates
    }
    class CustomsBrokerInvoice {
        +string declaration_number
    }
    class Document {
        <<abstract>>
        +uriorcurie id
        +string document_number
        +date document_date
        +Currency currency
        +decimal total_amount
    }
    class FreightInvoice {
        +string[] containers
        +decimal gross_weight
    }
    class ImportDeclaration {
        +string bl_number
        +decimal duty_amount
        +decimal consumption_tax_amount
    }
    class Invoice {
        <<abstract>>
        +uriorcurie supplier
        +string supplier_name_raw
        +string po_number
        +string bl_number
        +string contract_number
        +string registration_number
        +InvoiceLine[] lines
        +ChargeAmount[] charge_totals
        +decimal total_quantity
        +uriorcurie matched_po
        +uriorcurie matched_bl
        +uriorcurie matched_contract
        +uriorcurie matched_declaration
    }
    class InvoiceLine {
        +uriorcurie charge_type
        +string label_raw
        +decimal quantity
        +decimal unit_price
        +decimal amount
        +boolean unmapped
    }
    class PurchaseOrder {
        +uriorcurie supplier
        +decimal total_quantity
        +string contract_number
    }
    class Supplier {
        +uriorcurie id
        +string name
    }
    Document <|-- BillOfLading
    Invoice <|-- CommercialInvoice
    Document <|-- Contract
    Invoice <|-- CustomsBrokerInvoice
    Invoice <|-- FreightInvoice
    Document <|-- ImportDeclaration
    Document <|-- Invoice
    Document <|-- PurchaseOrder
    Contract --> "*" ChargeAmount : rates
    Invoice --> "*" InvoiceLine : lines
    Invoice --> "*" ChargeAmount : charge_totals
```

## クラス一覧

| クラス | 親 | 説明 | 宣言した項目 |
|---|---|---|---|
| `BillOfLading` | `Document` | 船荷証券 | `containers`, `gross_weight`, `total_quantity` |
| `ChargeAmount` |  | 費目ごとの合計（請求書の charge_totals、契約の rates で使う） | `charge_type`, `amount` |
| `CommercialInvoice` | `Invoice` | 商業請求書（輸出者） | `incoterms`, `country_of_origin`, `product_category` |
| `Contract` | `Document` | 取引契約・料金契約 | `supplier`, `incoterms`, `rates` |
| `CustomsBrokerInvoice` | `Invoice` | 通関業者請求書 | `declaration_number` |
| `Document`（抽象） |  | 取引書類の共通部分 | `id`, `document_number`, `document_date`, `currency`, `total_amount` |
| `FreightInvoice` | `Invoice` | 運賃請求書（船会社・フォワーダー） | `containers`, `gross_weight` |
| `ImportDeclaration` | `Document` | 輸入申告（輸入許可通知書） | `bl_number`, `duty_amount`, `consumption_tax_amount` |
| `Invoice`（抽象） | `Document` | 請求書（3種類の親クラス） | `supplier`, `supplier_name_raw`, `po_number`, `bl_number`, `contract_number`, `registration_number`, `lines`, `charge_totals`, `total_quantity`, `matched_po`, `matched_bl`, `matched_contract`, `matched_declaration` |
| `InvoiceLine` |  | 請求明細 | `charge_type`, `label_raw`, `quantity`, `unit_price`, `amount`, `unmapped` |
| `PurchaseOrder` | `Document` | 発注 | `supplier`, `total_quantity`, `contract_number` |
| `Supplier` |  | 取引先（SKOS の party 概念と対応） | `id`, `name` |

## 項目（スロット）一覧

| 項目 | 型 | 説明 | 使うクラス |
|---|---|---|---|
| `amount` | `decimal` |  | `ChargeAmount`, `InvoiceLine` |
| `bl_number` | `string` |  | `ImportDeclaration`, `Invoice` |
| `charge_totals` | `ChargeAmount[]` | 費目別合計（match ノードが明細から計算して付与） | `Invoice` |
| `charge_type` | `uriorcurie` | 費目（SKOS charge:xxx） | `ChargeAmount`, `InvoiceLine` |
| `consumption_tax_amount` | `decimal` |  | `ImportDeclaration` |
| `containers` | `string[]` |  | `BillOfLading`, `FreightInvoice` |
| `contract_number` | `string` |  | `Invoice`, `PurchaseOrder` |
| `country_of_origin` | `string` |  | `CommercialInvoice` |
| `currency` | `Currency` |  | `Document` |
| `declaration_number` | `string` |  | `CustomsBrokerInvoice` |
| `document_date` | `date` |  | `Document` |
| `document_number` | `string` | 書類番号 | `Document` |
| `duty_amount` | `decimal` |  | `ImportDeclaration` |
| `gross_weight` | `decimal` | 総重量（kg） | `BillOfLading`, `FreightInvoice` |
| `id` | `uriorcurie` |  | `Document`, `Supplier` |
| `incoterms` | `Incoterms` |  | `CommercialInvoice`, `Contract` |
| `label_raw` | `string` | 請求書に書かれた費目名（正規化前） | `InvoiceLine` |
| `lines` | `InvoiceLine[]` |  | `Invoice` |
| `matched_bl` | `uriorcurie` |  | `Invoice` |
| `matched_contract` | `uriorcurie` |  | `Invoice` |
| `matched_declaration` | `uriorcurie` |  | `Invoice` |
| `matched_po` | `uriorcurie` |  | `Invoice` |
| `name` | `string` |  | `Supplier` |
| `po_number` | `string` |  | `Invoice` |
| `product_category` | `string` |  | `CommercialInvoice` |
| `quantity` | `decimal` |  | `InvoiceLine` |
| `rates` | `ChargeAmount[]` | 契約単価 | `Contract` |
| `registration_number` | `string` | 適格請求書発行事業者登録番号 | `Invoice` |
| `supplier` | `uriorcurie` | 正規化後の取引先（party:xxx） | `Contract`, `Invoice`, `PurchaseOrder` |
| `supplier_name_raw` | `string` | 請求書に書かれた取引先名（正規化前） | `Invoice` |
| `total_amount` | `decimal` |  | `Document` |
| `total_quantity` | `decimal` |  | `BillOfLading`, `Invoice`, `PurchaseOrder` |
| `unit_price` | `decimal` |  | `InvoiceLine` |
| `unmapped` | `boolean` |  | `InvoiceLine` |

## 列挙型

- `Currency`: `JPY`, `USD`, `EUR`, `CNY`
- `Incoterms`: `EXW`, `FCA`, `FOB`, `CFR`, `CIF`, `CPT`, `CIP`, `DAP`, `DPU`, `DDP`
