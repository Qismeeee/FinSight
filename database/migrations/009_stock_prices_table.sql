-- Migration: 009_stock_prices_table.sql
-- Description: Create stock_prices table for market data agent
-- Created: 2025-12-15
-- Schema: public

-- Stock prices table for storing stock market data
CREATE TABLE IF NOT EXISTS public.stock_prices (
    id SERIAL PRIMARY KEY,
    ticker VARCHAR(10) NOT NULL,
    exchange VARCHAR(10),
    date DATE NOT NULL,
    open_price NUMERIC(15, 2),
    close_price NUMERIC(15, 2) NOT NULL,
    high_price NUMERIC(15, 2),
    low_price NUMERIC(15, 2),
    volume BIGINT,
    market_cap NUMERIC(20, 2),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT uq_ticker_date UNIQUE (ticker, date)
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_stock_ticker ON public.stock_prices(ticker);
CREATE INDEX IF NOT EXISTS idx_stock_date ON public.stock_prices(date DESC);
CREATE INDEX IF NOT EXISTS idx_stock_ticker_date ON public.stock_prices(ticker, date DESC);

COMMENT ON TABLE public.stock_prices IS 'Stock market data for Vietnamese stock exchanges (HOSE, HNX, UPCOM)';
COMMENT ON COLUMN public.stock_prices.ticker IS 'Stock ticker symbol (e.g., VPB, VCB, VNM)';
COMMENT ON COLUMN public.stock_prices.exchange IS 'Exchange name: HOSE, HNX, or UPCOM';
COMMENT ON COLUMN public.stock_prices.date IS 'Trading date';
COMMENT ON COLUMN public.stock_prices.close_price IS 'Closing price in VND';
COMMENT ON COLUMN public.stock_prices.volume IS 'Trading volume (number of shares)';
COMMENT ON COLUMN public.stock_prices.market_cap IS 'Market capitalization in VND';
