"""A private loopback SMTP delivery and POP3 retrieval fixture for one lab run."""
import asyncio
import email.policy
import hashlib
import json
import poplib
import smtplib
import socketserver
import sys
import tempfile
import threading
import uuid
from email.message import EmailMessage
from email.parser import BytesParser
from pathlib import Path

from aiosmtpd.smtp import SMTP

def run(out, count):
    ids = []
    with tempfile.TemporaryDirectory() as temp:
        inbox = Path(temp)
        transcript = []
        lock = threading.Lock()
        class Delivery:
            async def handle_DATA(self, server, session, envelope):
                message = BytesParser(policy=email.policy.default).parsebytes(envelope.original_content)
                if envelope.rcpt_tos != ["class@receiver.invalid"] or not message["Message-ID"]:
                    return "550 Invalid test recipient or ID"
                with lock:
                    idx = len(ids)+1
                    (inbox/f"{idx}.eml").write_bytes(envelope.original_content)
                    ids.append(str(message["Message-ID"]))
                    transcript.append({"protocol":"SMTP","event":"accepted","ordinal":idx,"id":ids[-1],
                                       "bytes":len(envelope.original_content)})
                return "250 2.0.0 stored"

        class Pop(socketserver.StreamRequestHandler):
            def handle(self):
                def reply(v):
                    self.wfile.write(v+b"\r\n")
                reply(b"+OK private course mailbox")
                user = authenticated = False
                while line := self.rfile.readline(4096):
                    cmd, _, arg = line.rstrip(b"\r\n").partition(b" ")
                    if cmd==b"QUIT":
                        reply(b"+OK goodbye")
                        return
                    if cmd==b"USER":
                        user = arg==b"learner"
                        reply(b"+OK" if user else b"-ERR unknown")
                        continue
                    if cmd==b"PASS":
                        authenticated = user and arg==b"local-fixture"
                        reply(b"+OK" if authenticated else b"-ERR invalid")
                        continue
                    if not authenticated:
                        reply(b"-ERR login required")
                        continue
                    with lock:
                        messages = [(inbox/f"{i+1}.eml").read_bytes() for i in range(len(ids))]
                        transcript.append({"protocol":"POP3","event":cmd.decode("ascii"),"argument":arg.decode("ascii")})
                    if cmd==b"STAT":
                        reply(f"+OK {len(messages)} {sum(map(len,messages))}".encode())
                    elif cmd in (b"UIDL",b"LIST") and not arg:
                        reply(b"+OK")
                        for i,data in enumerate(messages,1):
                            value = hashlib.sha256(data).hexdigest() if cmd==b"UIDL" else str(len(data))
                            reply(f"{i} {value}".encode())
                        reply(b".")
                    elif cmd==b"RETR" and arg.isdigit() and 1<=int(arg)<=len(messages):
                        data = messages[int(arg)-1]
                        reply(f"+OK {len(data)} octets".encode())
                        for raw in data.removesuffix(b"\r\n").split(b"\r\n"):
                            reply(b"."+raw if raw.startswith(b".") else raw)
                        reply(b".")
                    else:
                        reply(b"-ERR command or message unavailable")

        loop = asyncio.new_event_loop()
        smtp = loop.run_until_complete(loop.create_server(
            lambda: SMTP(Delivery(),hostname="receiver.invalid",loop=loop),"127.0.0.1",0))
        smtp_port = smtp.sockets[0].getsockname()[1]
        worker = threading.Thread(target=loop.run_forever,daemon=True)
        worker.start()
        try:
            with socketserver.ThreadingTCPServer(("127.0.0.1",0),Pop) as pop:
                listener = threading.Thread(target=pop.serve_forever,daemon=True)
                listener.start()
                try:
                    rows, originals = [], {}
                    run_id = uuid.uuid4().hex
                    for i in range(1,count+1):
                        msg = EmailMessage(policy=email.policy.SMTP)
                        msg["From"],msg["To"]="sender@lab.invalid","class@receiver.invalid"
                        msg["Message-ID"]=f"<{run_id}.{i}@lab.invalid>"
                        msg["Subject"]=f"Exercise {i}"
                        msg.set_content(f"message {i}\n.\n.leading dot\n..two dots\nend {i}\n")
                        originals[i] = msg
                        with smtplib.SMTP("127.0.0.1",smtp_port,local_hostname="sender.invalid",timeout=5) as client:
                            if client.send_message(msg):
                                raise RuntimeError("SMTP rejected recipient")
                    def login():
                        client=poplib.POP3("127.0.0.1",pop.server_address[1],timeout=5)
                        client.user("learner")
                        client.pass_("local-fixture")
                        return client
                    client = login()
                    try:
                        uids=client.uidl()[1]
                        listings={int(v.split()[0]):int(v.split()[1]) for v in client.list()[1]}
                        amount,total=client.stat()
                        for i in range(count,0,-1):
                            _,lines,_=client.retr(i)
                            raw=b"\r\n".join(lines)+b"\r\n"
                            original=originals[i]
                            parsed=BytesParser(policy=email.policy.default).parsebytes(raw)
                            digest=hashlib.sha256(raw).hexdigest()
                            (out/f"retrieved-{i}.eml").write_bytes(raw)
                            expected=original.as_bytes()
                            rows.append(dict(ordinal=i,id=str(parsed["Message-ID"]),uid=digest,
                                bytes=len(raw),passed=(raw==expected and listings[i]==len(raw)
                                    and parsed["Message-ID"]==original["Message-ID"]
                                    and parsed.get_content().splitlines()==original.get_content().splitlines()
                                    and uids[i-1].split()[1].decode()==digest)))
                        try:
                            client.retr(count+1)
                            negative = False
                        except poplib.error_proto:
                            negative = True
                    finally:
                        client.quit()
                    client=login()
                    try:
                        stable=client.uidl()[1]==uids
                    finally:
                        client.quit()
                    output=dict(rows=rows,stable_uids=stable,negative=negative,stat_count=amount,
                                stat_bytes=total,unique_ids=len(set(ids)),run_id=run_id)
                    (out/"mail-transactions.json").write_text(json.dumps(transcript,indent=2),encoding="utf-8")
                    (out/"mail-summary.json").write_text(json.dumps(output,indent=2),encoding="utf-8")
                finally:
                    pop.shutdown()
                    listener.join(2)
        finally:
            async def close_server():
                smtp.close()
                await smtp.wait_closed()
            asyncio.run_coroutine_threadsafe(close_server(),loop).result(timeout=5)
            loop.call_soon_threadsafe(loop.stop)
            worker.join(3)
            loop.close()

if __name__=="__main__":
    run(Path(sys.argv[1]),int(sys.argv[2]))
