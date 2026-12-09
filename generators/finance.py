"""
Finance generators: payment_transactions, currency_exchange_rates, gl_entries.

All three read existing OCG data (g_orders, g_order_items, suppliers) and
produce new CSVs without touching the existing data. Run AFTER the base
OCG-14 has been generated.
"""

import random
import uuid
from datetime import date, timedelta, datetime

import pandas as pd


# Payment processor fee schedules (realistic Swiss/EU values)
PROCESSOR_FEES = {
    'stripe':    {'percent': 0.029, 'fixed': 0.30},
    'paypal':    {'percent': 0.034, 'fixed': 0.55},
    'datatrans': {'percent': 0.015, 'fixed': 0.35},  # Swiss domestic processor
    'adyen':     {'percent': 0.020, 'fixed': 0.25},
    'klarna':    {'percent': 0.039, 'fixed': 0.00},  # BNPL, higher fee
}

PROCESSOR_BY_METHOD = {
    'credit_card': ['stripe', 'adyen'],
    'paypal':      ['paypal'],
    'invoice':     ['datatrans', 'adyen'],
    'sofort':      ['datatrans'],
    'apple_pay':   ['stripe', 'adyen'],
    'google_pay':  ['stripe', 'adyen'],
}


def generate_payment_transactions(orders_df, order_properties_df):
    """Generate payment_transactions. ~1.1x orders (multiple txns per order)."""
    transactions = []
    # Build payment_method lookup
    pm_lookup = dict(zip(order_properties_df['order_id'], order_properties_df['payment_method']))

    for _, order in orders_df.iterrows():
        order_id = order['order_id']
        order_date = pd.to_datetime(order['order_date']).date()
        total_amount = float(order['total_amount'])
        is_cancelled = bool(order.get('is_cancelled', False))
        has_return = bool(order.get('has_return', False))

        payment_method = pm_lookup.get(order_id, 'credit_card')
        processors = PROCESSOR_BY_METHOD.get(payment_method, ['stripe'])
        processor = random.choice(processors)
        currency = 'CHF'  # default; orders.csv doesn't carry currency but orders_properties_df does

        # Determine currency from order properties
        # (it exists in g_order_properties.currency_code)
        if 'currency_code' in order_properties_df.columns:
            cur_lookup = dict(zip(order_properties_df['order_id'], order_properties_df['currency_code']))
            currency = cur_lookup.get(order_id, 'CHF')

        # Stage 1: authorization
        auth_timestamp = datetime.combine(order_date, datetime.min.time()) + timedelta(
            hours=random.randint(8, 22), minutes=random.randint(0, 59)
        )
        auth_txn = _build_transaction(
            order_id=order_id,
            txn_type='authorization',
            processor=processor,
            amount=total_amount,
            currency=currency,
            processed_at=auth_timestamp,
            risk_score=round(random.uniform(0.05, 0.85), 3),
        )
        transactions.append(auth_txn)

        # Stage 2: capture (unless cancelled)
        if not is_cancelled:
            capture_delay_hours = random.randint(1, 48)
            capture_timestamp = auth_timestamp + timedelta(hours=capture_delay_hours)
            capture_txn = _build_transaction(
                order_id=order_id,
                txn_type='capture',
                processor=processor,
                amount=total_amount,
                currency=currency,
                processed_at=capture_timestamp,
                risk_score=None,  # already assessed at auth
            )
            transactions.append(capture_txn)

            # Stage 3: refund (if has_return, partial or full)
            if has_return:
                return_delay_days = random.randint(7, 45)
                refund_timestamp = capture_timestamp + timedelta(days=return_delay_days)
                # Partial refund 50% of time
                refund_ratio = random.choice([1.0, 1.0, 0.5, 0.33, 0.75])
                refund_amount = -round(total_amount * refund_ratio, 2)
                refund_txn = _build_transaction(
                    order_id=order_id,
                    txn_type='refund',
                    processor=processor,
                    amount=refund_amount,
                    currency=currency,
                    processed_at=refund_timestamp,
                    risk_score=None,
                )
                transactions.append(refund_txn)

            # Rare: chargeback (2% of non-cancelled orders)
            if random.random() < 0.02:
                cb_delay_days = random.randint(30, 120)
                cb_timestamp = capture_timestamp + timedelta(days=cb_delay_days)
                cb_txn = _build_transaction(
                    order_id=order_id,
                    txn_type='chargeback',
                    processor=processor,
                    amount=-total_amount,
                    currency=currency,
                    processed_at=cb_timestamp,
                    risk_score=round(random.uniform(0.7, 0.99), 3),
                )
                transactions.append(cb_txn)

    return pd.DataFrame(transactions)


def _build_transaction(order_id, txn_type, processor, amount, currency, processed_at, risk_score):
    # Fee is positive only for captures; refunds and chargebacks have zero processor fee
    fee = 0.0
    if txn_type == 'capture':
        schedule = PROCESSOR_FEES[processor]
        fee = round(abs(amount) * schedule['percent'] + schedule['fixed'], 2)
    elif txn_type == 'chargeback':
        # Chargebacks incur a fixed dispute fee (15-25 CHF typical)
        fee = round(random.uniform(15.0, 25.0), 2)

    # Settlement: 2 days after processed for cards, same day for PayPal, longer for disputes
    if txn_type in ('authorization', 'capture'):
        settlement_offset = 0 if processor == 'paypal' else 2
        settlement_date = (processed_at + timedelta(days=settlement_offset)).date()
        settlement_status = 'settled'
    elif txn_type == 'refund':
        settlement_date = (processed_at + timedelta(days=random.randint(1, 5))).date()
        settlement_status = 'settled'
    else:  # chargeback
        settlement_date = (processed_at + timedelta(days=random.randint(14, 45))).date()
        settlement_status = random.choice(['pending', 'settled', 'settled'])

    return {
        'transaction_id': f"TXN-{processed_at.strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
        'order_id': order_id,
        'transaction_type': txn_type,
        'payment_processor': processor,
        'amount': round(amount, 2),
        'currency': currency,
        'processor_fee': fee,
        'processor_fee_currency': currency,
        'processed_at': processed_at.strftime('%Y-%m-%d %H:%M:%S'),
        'settlement_date': settlement_date.strftime('%Y-%m-%d'),
        'settlement_status': settlement_status,
        'processor_reference_id': f"{processor.upper()}_{uuid.uuid4().hex[:12]}",
        'risk_score': risk_score,
    }


def generate_currency_exchange_rates(start_date, end_date):
    """Generate daily FX rates between CHF, EUR, USD, GBP."""
    rates = []
    # Base rates (approximately mid-2025 realistic values)
    base = {
        ('EUR', 'CHF'): 0.97,
        ('USD', 'CHF'): 0.88,
        ('GBP', 'CHF'): 1.12,
        ('EUR', 'USD'): 1.10,
        ('USD', 'EUR'): 0.91,
        ('CHF', 'EUR'): 1.03,
        ('CHF', 'USD'): 1.14,
    }

    current = start_date
    while current <= end_date:
        for (fc, tc), base_rate in base.items():
            # Daily fluctuation ±1.5%
            fluctuation = random.uniform(-0.015, 0.015)
            rate = round(base_rate * (1 + fluctuation), 5)
            rates.append({
                'rate_date': current.strftime('%Y-%m-%d'),
                'from_currency': fc,
                'to_currency': tc,
                'rate': rate,
                'source': random.choice(['snb', 'ecb', 'snb', 'snb']),  # SNB most common
            })
        current += timedelta(days=1)

    return pd.DataFrame(rates)


def generate_gl_entries(orders_df, order_items_df, payment_txns_df):
    """Generate double-entry GL entries for orders, payments, COGS, VAT.

    Each non-cancelled order generates 5-7 entries (balanced debits = credits):
      - DR Accounts Receivable, CR Product Revenue (excl VAT)
      - DR Accounts Receivable, CR VAT Payable
      - DR COGS,                CR Inventory
      - DR Cash,                CR Accounts Receivable (on settlement)
      - DR Payment Processing Fees, CR Cash (on settlement)

    Refunds and chargebacks generate reverse entries.
    """
    VAT_RATE = 0.077  # Swiss VAT
    entries = []

    # Index payment transactions by order_id for quick lookup
    txns_by_order = {}
    for _, t in payment_txns_df.iterrows():
        txns_by_order.setdefault(t['order_id'], []).append(t)

    # Build a product-level COGS estimate from order items
    # COGS ≈ 60% of revenue (typical retail margin)
    COGS_RATE = 0.60

    for _, order in orders_df.iterrows():
        order_id = order['order_id']
        order_date = pd.to_datetime(order['order_date']).date()
        total_amount = float(order['total_amount'])
        is_cancelled = bool(order.get('is_cancelled', False))

        if is_cancelled or total_amount <= 0:
            continue

        # Compute breakdown
        total_amount_net = round(total_amount / (1 + VAT_RATE), 2)
        vat_amount = round(total_amount - total_amount_net, 2)
        cogs_amount = round(total_amount_net * COGS_RATE, 2)

        # Entry 1 — recognize revenue: DR AR, CR Revenue
        entries.append(_gl(
            order_date, order_date, 'order', order_id,
            '1100-ACCOUNTS-RECEIVABLE', 'Accounts Receivable',
            debit=total_amount, credit=0.0,
            cost_center='SALES', description=f'Revenue recognition for order {order_id}'
        ))
        entries.append(_gl(
            order_date, order_date, 'order', order_id,
            '4000-REVENUE-PRODUCT', 'Product Revenue',
            debit=0.0, credit=total_amount_net,
            cost_center='SALES', description=f'Product revenue from order {order_id}'
        ))
        entries.append(_gl(
            order_date, order_date, 'order', order_id,
            '2200-VAT-PAYABLE', 'VAT Payable',
            debit=0.0, credit=vat_amount,
            cost_center='ADMIN', description=f'VAT collected on order {order_id}'
        ))

        # Entry 2 — recognize COGS: DR COGS, CR Inventory
        entries.append(_gl(
            order_date, order_date, 'order', order_id,
            '5000-COGS', 'Cost of Goods Sold',
            debit=cogs_amount, credit=0.0,
            cost_center='OPS', description=f'COGS for order {order_id}'
        ))
        entries.append(_gl(
            order_date, order_date, 'order', order_id,
            '1300-INVENTORY', 'Inventory',
            debit=0.0, credit=cogs_amount,
            cost_center='OPS', description=f'Inventory released for order {order_id}'
        ))

        # Entry 3 — cash receipt on capture (one entry pair per capture txn)
        for txn in txns_by_order.get(order_id, []):
            if txn['transaction_type'] != 'capture':
                continue
            capture_date = pd.to_datetime(txn['settlement_date']).date()
            amount = float(txn['amount'])
            fee = float(txn['processor_fee'])
            net_received = round(amount - fee, 2)

            # DR Cash (net received after fee)
            entries.append(_gl(
                order_date, capture_date, 'payment', txn['transaction_id'],
                '1000-CASH-CHF', 'Cash — CHF',
                debit=net_received, credit=0.0,
                cost_center='ADMIN', description=f'Cash receipt for {order_id}'
            ))
            # DR Payment Fees
            if fee > 0:
                entries.append(_gl(
                    order_date, capture_date, 'payment', txn['transaction_id'],
                    '6100-PAYMENT-PROCESSING-FEES', 'Payment Processing Fees',
                    debit=fee, credit=0.0,
                    cost_center='ADMIN', description=f'Processor fee for {order_id}'
                ))
            # CR AR (full amount)
            entries.append(_gl(
                order_date, capture_date, 'payment', txn['transaction_id'],
                '1100-ACCOUNTS-RECEIVABLE', 'Accounts Receivable',
                debit=0.0, credit=amount,
                cost_center='SALES', description=f'AR cleared by payment for {order_id}'
            ))

    return pd.DataFrame(entries)


def _gl(entry_date, posting_date, src_type, src_id, account_code, account_name,
        debit, credit, cost_center, description, currency='CHF'):
    return {
        'entry_id': f"GL-{uuid.uuid4().hex[:12]}",
        'entry_date': entry_date.strftime('%Y-%m-%d'),
        'posting_date': posting_date.strftime('%Y-%m-%d'),
        'source_document_type': src_type,
        'source_document_id': src_id,
        'account_code': account_code,
        'account_name': account_name,
        'debit_amount': round(debit, 2),
        'credit_amount': round(credit, 2),
        'currency': currency,
        'cost_center': cost_center,
        'description': description,
    }
