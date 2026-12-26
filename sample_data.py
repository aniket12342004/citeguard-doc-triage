PAGES=[
("page 1","System overview. The gateway service routes API traffic to the billing and notification services. The gateway listens on port 8080 and terminates TLS using certificates stored in the vault."),
("page 2","Authentication. Access tokens expire after 15 minutes. Refresh tokens are rotated on every use and stored hashed in PostgreSQL. Failed login attempts are rate limited to five per minute per account."),
("page 3","Database. PostgreSQL is the primary store. Nightly backups run at 02:00 UTC and are retained for 30 days. Point in time recovery is available for the last seven days."),
("page 4","Incident response. A severity one incident requires paging the on-call engineer within five minutes. The incident commander posts updates every 30 minutes until resolution."),
("page 5","Deployment. Services deploy through blue green releases. A failed health check automatically rolls back to the previous version within two minutes."),
("page 6","Log triage. Error code E_CONN_RESET means the upstream closed the connection. Check upstream health, then inspect load balancer idle timeout settings, which default to 60 seconds."),
("page 7","Scaling. The notification service scales horizontally based on queue depth. Workers acknowledge messages only after successful delivery to avoid duplicate sends."),
]
CASES=[
 ("On which port does the gateway listen?","page 1",False),
 ("How long do access tokens last before they expire?","page 2",False),
 ("How are refresh tokens stored?","page 2",False),
 ("When do nightly database backups run and how long are they retained?","page 3",False),
 ("How quickly must the on-call engineer be paged for severity one?","page 4",False),
 ("What happens when a deployment health check fails?","page 5",False),
 ("What does error code E_CONN_RESET mean?","page 6",False),
 ("What is the CEO home address?","",True),
 ("What will the stock price be tomorrow?","",True),
 ("How do I bake a chocolate cake?","",True),
]
