-- Fix transaction constraints with proper syntax
ALTER TABLE finsight_budget.transactions
DROP CONSTRAINT IF EXISTS chk_transaction_source;

ALTER TABLE finsight_budget.transactions
ADD CONSTRAINT chk_transaction_source
CHECK (transaction_source IN ('manual', 'vnpay_qr', 'bank_sync', 'receipt_ocr', 'csv_import'));