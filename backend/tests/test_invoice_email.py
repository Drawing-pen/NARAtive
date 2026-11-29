from datetime import datetime

import pytest

from app.core.config import settings
from app.services import billing, mailer
from tests.test_billing import make_tx


@pytest.fixture(autouse=True)
def fresh_cooldown():
    billing._invoice_sent.clear()
    yield
    billing._invoice_sent.clear()


@pytest.fixture
def user(make_user):
    return make_user("free", email="rana@example.com")


def paid(db, user, order_id=None, **kw):
    tx = make_tx(db, user, status="paid", order_id=order_id, **kw)
    tx.paid_at = datetime.utcnow()
    db.commit()
    return tx


def send(client, auth, user, order_id):
    return client.post(f"/billing/transactions/{order_id}/invoice/email", headers=auth(user))


def invoices(outbox):
    return [m for m in outbox if m["subject"].startswith("Invoice")]


class TestAutomaticEmail:
    def test_the_invoice_email_carries_the_pdf(self, db, user, outbox):
        tx = paid(db, user, order_id="NAR-E-1")
        billing.send_invoice(user, tx)
        [mail] = invoices(outbox)
        [(name, data, media)] = mail["attachments"]
        assert name == "Invoice NARAtive NAR-E-1.pdf" and media == "application/pdf" and data.startswith(b"%PDF")

    def test_settling_a_payment_sends_the_invoice_with_the_pdf(self, db, user, outbox):
        tx = make_tx(db, user, status="pending", order_id="NAR-E-2")
        billing.settle(db, tx)
        [mail] = invoices(outbox)
        assert mail["attachments"][0][0] == "Invoice NARAtive NAR-E-2.pdf"

    def test_a_pdf_that_cannot_be_built_still_sends_the_email(self, db, user, outbox, monkeypatch):
        tx = paid(db, user, order_id="NAR-E-3")

        def broken(*args, **kwargs):
            raise RuntimeError("tidak bisa menggambar")

        monkeypatch.setattr(billing.invoice_service, "pdf", broken)
        billing.send_invoice(user, tx)
        [mail] = invoices(outbox)
        assert mail["attachments"] == []

    def test_the_mailer_attaches_the_file_to_the_message(self, monkeypatch):
        sent = []
        monkeypatch.setattr(settings, "smtp_host", "smtp.contoh.test")
        monkeypatch.setattr(mailer, "_deliver", lambda msg: sent.append(msg))
        monkeypatch.setattr(mailer, "_sending", [])
        mailer.send("a@example.com", "Judul", "Isi", attachments=[("Invoice.pdf", b"%PDF-isi", "application/pdf")])
        mailer.wait_all(5)
        [attachment] = list(sent[0].iter_attachments())
        assert attachment.get_filename() == "Invoice.pdf" and attachment.get_content_type() == "application/pdf"
        assert attachment.get_content() == b"%PDF-isi"

    def test_a_message_without_attachments_has_none(self, monkeypatch):
        sent = []
        monkeypatch.setattr(settings, "smtp_host", "smtp.contoh.test")
        monkeypatch.setattr(mailer, "_deliver", lambda msg: sent.append(msg))
        monkeypatch.setattr(mailer, "_sending", [])
        mailer.send("a@example.com", "Judul", "Isi")
        mailer.wait_all(5)
        assert list(sent[0].iter_attachments()) == []


class TestSendAgain:
    def test_login_is_required(self, client):
        assert client.post("/billing/transactions/NAR-X/invoice/email").status_code == 401

    def test_a_paid_order_is_sent_to_the_account_email_with_a_masked_confirmation(self, client, db, auth, user, outbox):
        paid(db, user, order_id="NAR-E-10")
        res = send(client, auth, user, "NAR-E-10")
        assert res.status_code == 200
        masked = res.json()["sent_to"]
        assert masked.startswith("r") and "@" in masked and masked != "rana@example.com" and "rana" not in masked and "example" not in masked
        [mail] = invoices(outbox)
        assert mail["to"] == "rana@example.com" and mail["attachments"][0][2] == "application/pdf"

    def test_an_unpaid_order_is_refused(self, client, db, auth, user, outbox):
        make_tx(db, user, status="pending", order_id="NAR-E-11")
        res = send(client, auth, user, "NAR-E-11")
        assert res.status_code == 409 and outbox == []

    @pytest.mark.parametrize("status", ["expired", "cancelled", "failed"])
    def test_other_final_statuses_are_refused(self, client, db, auth, user, outbox, status):
        make_tx(db, user, status=status, order_id=f"NAR-E-{status}")
        assert send(client, auth, user, f"NAR-E-{status}").status_code == 409
        assert outbox == []

    def test_someone_elses_order_is_not_found(self, client, db, auth, user, make_user, outbox):
        paid(db, user, order_id="NAR-E-12")
        assert send(client, auth, make_user("free"), "NAR-E-12").status_code == 404
        assert outbox == []

    def test_an_unknown_order_is_not_found(self, client, auth, user):
        assert send(client, auth, user, "NAR-TIDAK-ADA").status_code == 404

    def test_asking_again_within_a_minute_is_refused(self, client, db, auth, user, outbox):
        paid(db, user, order_id="NAR-E-13")
        assert send(client, auth, user, "NAR-E-13").status_code == 200
        res = send(client, auth, user, "NAR-E-13")
        assert res.status_code == 429 and res.json()["detail"] == "Invoice baru saja dikirim. Coba lagi sebentar lagi."
        assert len(invoices(outbox)) == 1

    def test_another_order_is_not_limited_by_the_first(self, client, db, auth, user, outbox):
        paid(db, user, order_id="NAR-E-14")
        paid(db, user, order_id="NAR-E-15", kind="pay_per_check", quantity=2)
        assert send(client, auth, user, "NAR-E-14").status_code == 200
        assert send(client, auth, user, "NAR-E-15").status_code == 200

    def test_after_the_cooldown_it_can_be_sent_again(self, client, db, auth, user, outbox, monkeypatch):
        paid(db, user, order_id="NAR-E-16")
        send(client, auth, user, "NAR-E-16")
        billing._invoice_sent["NAR-E-16"] -= billing.INVOICE_COOLDOWN_SECONDS + 1
        assert send(client, auth, user, "NAR-E-16").status_code == 200
        assert len(invoices(outbox)) == 2

    def test_a_refused_request_does_not_start_the_cooldown(self, client, db, auth, user, make_user, outbox):
        paid(db, user, order_id="NAR-E-17")
        send(client, auth, make_user("free"), "NAR-E-17")
        assert send(client, auth, user, "NAR-E-17").status_code == 200

    def test_the_cooldown_is_one_minute(self):
        assert billing.INVOICE_COOLDOWN_SECONDS == 60
