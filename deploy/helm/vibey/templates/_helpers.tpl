{{- define "vibey.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "vibey.fullname" -}}
{{- printf "%s-%s" .Release.Name (include "vibey.name" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "vibey.labels" -}}
app.kubernetes.io/name: {{ include "vibey.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
{{- end -}}

{{- define "vibey.serviceAccountName" -}}
{{- if .Values.serviceAccount.create -}}
{{- default (include "vibey.fullname" .) .Values.serviceAccount.name -}}
{{- else -}}
{{- default "default" .Values.serviceAccount.name -}}
{{- end -}}
{{- end -}}

{{/*
The DSN is the one piece of config that must never be assembled in two
places: an existing Secret wins outright, otherwise the built-in postgres
Service is addressed by its in-cluster DNS name.
*/}}
{{- define "vibey.dsnSecretName" -}}
{{- if .Values.dsn.existingSecret -}}
{{- .Values.dsn.existingSecret -}}
{{- else -}}
{{- printf "%s-dsn" (include "vibey.fullname" .) -}}
{{- end -}}
{{- end -}}

{{- define "vibey.dsnSecretKey" -}}
{{- if .Values.dsn.existingSecret -}}
{{- .Values.dsn.existingSecretKey -}}
{{- else -}}
dsn
{{- end -}}
{{- end -}}

{{/*
The owner's DSN (ADR-0055): the role that runs migrations and owns the tables.
Empty means a single-DSN install -- an existing Secret whose owner key is not
named (`dsn.existingSecretMigrateKey`, empty by default) -- where the worker
migrates as the one role and `vibey doctor` reports the ledger guard as not in
force.
*/}}
{{- define "vibey.migrateSecretKey" -}}
{{- if .Values.dsn.existingSecret -}}
{{- .Values.dsn.existingSecretMigrateKey -}}
{{- else -}}
migrate-dsn
{{- end -}}
{{- end -}}

{{/*
`vibey migrate`, as an init container: the only place the owner's DSN is mounted.
It applies migrations, creates the application role if it is missing, and grants it
exactly the declared privileges, then fails the pod if the application's DSN could
still rewrite the ledger. The workload that follows gets the application's DSN only.
*/}}
{{- define "vibey.migrateInitContainer" -}}
{{- if include "vibey.migrateSecretKey" . }}
- name: migrate
  image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
  imagePullPolicy: {{ .Values.image.pullPolicy }}
  args: ["migrate"]
  env:
    - name: VIBEY_PG_MIGRATE_URL
      valueFrom:
        secretKeyRef:
          name: {{ include "vibey.dsnSecretName" . }}
          key: {{ include "vibey.migrateSecretKey" . }}
    - name: VIBEY_PG_URL
      valueFrom:
        secretKeyRef:
          name: {{ include "vibey.dsnSecretName" . }}
          key: {{ include "vibey.dsnSecretKey" . }}
  securityContext: {{- toYaml .Values.securityContext | nindent 4 }}
{{- end }}
{{- end -}}

{{/*
worker.project is a UUID, and two readers need it: the worker's --project
argument and the KEDA scaler's SQL. The SQL is why it is checked here --
a value interpolated into a query has to be proven to be the shape it
claims before it gets there. Every spelling Python's uuid.UUID accepts
(braces, a urn:uuid: prefix, hyphens or none) is accepted; what reaches
SQL is the bare 32 hex digits, which PostgreSQL's uuid input reads as-is.
*/}}
{{- define "vibey.workerProjectHex" -}}
{{- $raw := .Values.worker.project | toString | lower -}}
{{- $hex := $raw | replace "urn:" "" | replace "uuid:" "" | replace "{" "" | replace "}" "" | replace "-" "" -}}
{{- if not (regexMatch "^[0-9a-f]{32}$" $hex) -}}
{{- fail (printf "worker.project must be a project UUID (the id `vibey new` prints), got %q" (toString .Values.worker.project)) -}}
{{- end -}}
{{- $hex -}}
{{- end -}}

{{/*
The same project as a canonical dashed UUID, which is how vibey spells it in a
queue name (QueueNames.project_queue).
*/}}
{{- define "vibey.workerProjectUuid" -}}
{{- $hex := include "vibey.workerProjectHex" . -}}
{{- printf "%s-%s-%s-%s-%s" (substr 0 8 $hex) (substr 8 12 $hex) (substr 12 16 $hex) (substr 16 20 $hex) (substr 20 32 $hex) -}}
{{- end -}}

{{/*
The in-cluster Ollama endpoint, fully qualified for the same reason the DSN
is: a bare Service name resolves only inside this namespace, and nothing
guarantees every reader lives here. Root form, no path -- vibey's own
client wants the server root; the local runner's OpenAI-compatible backend
(gptossloop, and qwenloop when on) appends /v1 where it is wired, in
worker.yaml.
*/}}
{{- define "vibey.ollamaURL" -}}
{{- printf "http://%s-ollama.%s.svc.%s:%v" (include "vibey.fullname" .) .Release.Namespace .Values.clusterDomain .Values.ollama.service.port -}}
{{- end -}}

{{- define "vibey.ollamaImage" -}}
{{- $image := .Values.ollama.image -}}
{{- if $image.digest -}}
{{- printf "%s:%s@%s" $image.repository (toString $image.tag) $image.digest -}}
{{- else -}}
{{- printf "%s:%s" $image.repository (toString $image.tag) -}}
{{- end -}}
{{- end -}}

{{/*
The pull Job's pod template, kept in one place so its hash can name the Job.
A Job's pod template is immutable: an upgrade that changed any of it under
the same name would fail outright. Naming the Job after the template means
a changed model, image or endpoint is a NEW Job (and the old one is pruned
with the release), while an upgrade that changes none of it re-applies the
same object and pulls nothing. The labels here are deliberately the stable
selector set, not vibey.labels: those carry the chart version, which would
make every chart bump a re-pull for no reason.
*/}}
{{- define "vibey.ollamaPullTemplate" -}}
metadata:
  labels:
    app.kubernetes.io/name: {{ include "vibey.name" . }}
    app.kubernetes.io/instance: {{ .Release.Name }}
    app.kubernetes.io/component: ollama-pull
spec:
  restartPolicy: Never
  securityContext: {{- toYaml .Values.ollama.podSecurityContext | nindent 4 }}
  containers:
    - name: pull
      image: {{ include "vibey.ollamaImage" . | quote }}
      imagePullPolicy: {{ .Values.ollama.image.pullPolicy }}
      # The ollama image has no curl. Its own CLI is the client instead:
      # `ollama pull` POSTs /api/pull to the server named by OLLAMA_HOST and
      # streams progress, and the weights land on the server's volume, not
      # here. The model reaches the shell as an environment variable, never
      # spliced into the script, so a value cannot become a command.
      command: ["sh", "-c"]
      args:
        - |
          set -eu
          # The Job and the server start together. A pull against a server
          # that is not listening yet is an attempt burned for nothing.
          until ollama list >/dev/null 2>&1; do
            echo "waiting for ollama at $OLLAMA_HOST"
            sleep 5
          done
          {{- if .Values.ollama.qwenloopFeature }}
          ollama pull "$OLLAMA_PULL_MODEL"
          # qwenloop's Qwen model, beside the default (ADR-0064).
          exec ollama pull "$OLLAMA_PULL_QWEN_MODEL"
          {{- else }}
          exec ollama pull "$OLLAMA_PULL_MODEL"
          {{- end }}
      env:
        - name: OLLAMA_HOST
          value: {{ include "vibey.ollamaURL" . | quote }}
        - name: OLLAMA_PULL_MODEL
          value: {{ required "ollama.model is required when ollama.pull.enabled" .Values.ollama.model | quote }}
        {{- if .Values.ollama.qwenloopFeature }}
        - name: OLLAMA_PULL_QWEN_MODEL
          value: {{ required "ollama.qwenModel is required when ollama.qwenloopFeature" .Values.ollama.qwenModel | quote }}
        {{- end }}
        # The client never needs a home of its own; point it somewhere a
        # non-root uid can write rather than at an unwritable "/".
        - name: HOME
          value: /tmp
      securityContext: {{- toYaml .Values.ollama.securityContext | nindent 8 }}
      resources: {{- toYaml .Values.ollama.pull.resources | nindent 8 }}
{{- end -}}

{{/*
Format a container image from a dictionary with repository, tag, and optional digest.
*/}}
{{- define "vibey.image" -}}
{{- $img := . -}}
{{- if $img.digest -}}
{{- printf "%s:%s@%s" $img.repository (toString $img.tag) $img.digest -}}
{{- else -}}
{{- printf "%s:%s" $img.repository (toString $img.tag) -}}
{{- end -}}
{{- end -}}

{{/*
Format a fully qualified in-cluster Service URL for an operational surface component.
Usage: include "vibey.surfaceURL" (dict "root" $ "name" "component-name" "port" 1234 "scheme" "http")
*/}}
{{- define "vibey.surfaceURL" -}}
{{- $scheme := default "http" .scheme -}}
{{- printf "%s://%s-%s.%s.svc.%s:%v" $scheme (include "vibey.fullname" .root) .name .root.Release.Namespace .root.Values.clusterDomain .port -}}
{{- end -}}


{{/*
The environment variable a surface database's password reaches the postgres
container under: VIBEY_DB_PASSWORD_<NAME>, upper-cased, non-alphanumerics as _.
*/}}
{{- define "vibey.surfaceDbPasswordEnv" -}}
{{- printf "VIBEY_DB_PASSWORD_%s" (regexReplaceAll "[^A-Z0-9]" (upper .) "_") -}}
{{- end -}}

{{/*
A surface database's own password (postgres.additionalDatabasePasswords), which
must be set: a surface without one would have no role but the owner to use.
*/}}
{{- define "vibey.surfaceDbPassword" -}}
{{- $password := index .root.Values.postgres.additionalDatabasePasswords .name -}}
{{- if not $password -}}
{{- fail (printf "postgres.additionalDatabasePasswords.%s must be set: each surface database has a role of its own (ADR-0055)" .name) -}}
{{- end -}}
{{- $password -}}
{{- end -}}

{{/*
The surface environment of a vibey process: the URL and credential variables of every enabled
surface (ADR-0047 §14, lane S29). Called as `include "vibey.surfaceEnv" (dict "root" $ "only" "")`.
`only` is "" for every surface, which is what the worker renders, or one surface's name
(tracker, docs, secrets, files, email, sms, messaging, configuration, cache, bus, blob, siem),
which renders just that surface. Any other value fails the render. The queue reaper's variables
belong to the worker, not to a surface, so only the all-surfaces render carries them, and a
narrowed render that passes "reaper" true (the worker's, when the surfaces run in lanes).
Moved here verbatim from worker.yaml; the goldens are byte-for-byte unchanged.
*/}}
{{- define "vibey.surfaceEnv" -}}
{{- $root := .root -}}
{{- $only := .only | default "" -}}
{{- $fullName := include "vibey.fullname" $root -}}
{{- if not (has $only (list "" "tracker" "docs" "secrets" "files" "email" "sms" "messaging" "configuration" "cache" "bus" "blob" "siem")) -}}
{{- fail (printf "vibey.surfaceEnv: unknown surface %q" $only) -}}
{{- end -}}
            {{- if and $root.Values.surfaces $root.Values.surfaces.enabled }}
            {{- if and (or (eq $only "") (eq $only "tracker")) $root.Values.surfaces.plane.enabled }}
            - name: VIBEY_TRACKER_URL
              value: {{ include "vibey.surfaceURL" (dict "root" $root "name" "plane-api" "port" 8000) | quote }}
            - name: VIBEY_TRACKER_TOKEN
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-plane-token
                  key: token
                  optional: true
            - name: VIBEY_TRACKER_WORKSPACE_SLUG
              value: {{ $root.Values.surfaces.plane.workspaceSlug | quote }}
            - name: VIBEY_TRACKER_PROJECT_ID
              value: {{ $root.Values.surfaces.plane.projectId | quote }}
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "docs")) $root.Values.surfaces.bookstack.enabled }}
            - name: VIBEY_DOCS_URL
              value: {{ include "vibey.surfaceURL" (dict "root" $root "name" "bookstack" "port" 80) | quote }}
            - name: VIBEY_DOCS_TOKEN_ID
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-bookstack-token
                  key: token-id
                  optional: true
            - name: VIBEY_DOCS_TOKEN_SECRET
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-bookstack-token
                  key: token-secret
                  optional: true
            - name: VIBEY_DOCS_BOOK_ID
              value: {{ $root.Values.surfaces.bookstack.bookId | quote }}
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "secrets")) $root.Values.surfaces.openbao.enabled }}
            - name: VIBEY_SECRETS_URL
              value: {{ include "vibey.surfaceURL" (dict "root" $root "name" "openbao" "port" 8200) | quote }}
            - name: VIBEY_SECRETS_TOKEN
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-openbao
                  key: root-token
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "files")) $root.Values.surfaces.nextcloud.enabled }}
            - name: VIBEY_FILES_URL
              value: {{ include "vibey.surfaceURL" (dict "root" $root "name" "nextcloud" "port" 80) | quote }}
            - name: VIBEY_FILES_USER
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-nextcloud
                  key: username
            - name: VIBEY_FILES_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-nextcloud
                  key: password
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "email")) $root.Values.surfaces.postfix.enabled }}
            - name: VIBEY_EMAIL_SMTP_HOST
              value: {{ printf "%s-postfix.%s.svc.%s" $fullName $root.Release.Namespace $root.Values.clusterDomain | quote }}
            - name: VIBEY_EMAIL_SMTP_PORT
              value: "587"
            - name: VIBEY_EMAIL_USERNAME
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-postfix
                  key: username
            - name: VIBEY_EMAIL_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-postfix
                  key: password
            - name: VIBEY_EMAIL_FROM
              value: {{ printf "vibey@%s" $root.Values.surfaces.postfix.domain | quote }}
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "sms")) $root.Values.surfaces.kannel.enabled }}
            - name: VIBEY_SMS_URL
              value: {{ printf "%s/cgi-bin/sendsms" (include "vibey.surfaceURL" (dict "root" $root "name" "kannel" "port" 13013)) | quote }}
            - name: VIBEY_SMS_USERNAME
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-kannel
                  key: username
            - name: VIBEY_SMS_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-kannel
                  key: password
            - name: VIBEY_SMS_SENDER
              value: {{ $root.Values.surfaces.kannel.sender | quote }}
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "messaging")) $root.Values.surfaces.synapse.enabled }}
            - name: VIBEY_MESSAGING_URL
              value: {{ include "vibey.surfaceURL" (dict "root" $root "name" "synapse" "port" 8008) | quote }}
            - name: VIBEY_MESSAGING_TOKEN
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-synapse
                  key: access-token
            - name: VIBEY_MESSAGING_ROOM_ID
              value: {{ $root.Values.surfaces.synapse.roomId | quote }}
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "configuration")) $root.Values.surfaces.infisical.enabled }}
            - name: VIBEY_CONFIG_STORE_URL
              value: {{ include "vibey.surfaceURL" (dict "root" $root "name" "infisical" "port" 8080) | quote }}
            - name: VIBEY_CONFIG_STORE_TOKEN
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-infisical-token
                  key: machine-token
                  optional: true
            - name: VIBEY_CONFIG_STORE_PROJECT_ID
              value: {{ $root.Values.surfaces.infisical.projectId | quote }}
            - name: VIBEY_CONFIG_STORE_ENVIRONMENT
              value: {{ $root.Values.surfaces.infisical.environment | quote }}
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "cache")) $root.Values.surfaces.redis.enabled }}
            - name: VIBEY_CACHE_URL
              value: {{ printf "redis://%s-redis.%s.svc.%s:6379/0" $fullName $root.Release.Namespace $root.Values.clusterDomain | quote }}
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "bus")) $root.Values.surfaces.rabbitmq.enabled }}
            {{- if include "vibey.brokerEnabled" $root }}
            - name: VIBEY_BUS_URL
              value: {{ include "vibey.surfaceURL" (dict "root" $root "name" "rabbitmq" "port" 15672) | quote }}
            - name: VIBEY_BUS_USERNAME
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-rabbitmq
                  key: username
            - name: VIBEY_BUS_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-rabbitmq
                  key: password
            {{- end }}
            {{- end }}
            {{- if or (eq $only "") .reaper }}
            {{- /* The queue reaper's thresholds, as code (ADR-0056). The same ones judge the
                   PostgreSQL job queue, so they are set with or without a broker. */}}
            {{- with $root.Values.worker.queueReap }}
            - name: VIBEY_QUEUE_REAP_ENABLED
              value: {{ .enabled | quote }}
            - name: VIBEY_QUEUE_REAP_INTERVAL_SECONDS
              value: {{ .intervalSeconds | int | quote }}
            - name: VIBEY_QUEUE_REAP_LEASE_GRACE_SECONDS
              value: {{ .leaseGraceSeconds | int | quote }}
            - name: VIBEY_QUEUE_REAP_STALE_READY_SECONDS
              value: {{ .staleReadySeconds | int | quote }}
            - name: VIBEY_QUEUE_REAP_DEAD_LETTER_MIN_DEPTH
              value: {{ .deadLetterMinDepth | int | quote }}
            - name: VIBEY_QUEUE_REAP_DEAD_LETTER_PEEK_LIMIT
              value: {{ .deadLetterPeekLimit | int | quote }}
            - name: VIBEY_QUEUE_REAP_OWNED_QUEUE_PATTERN
              value: {{ .ownedQueuePattern | quote }}
            - name: VIBEY_QUEUE_REAP_DEAD_LETTER_QUEUE_PATTERN
              value: {{ .deadLetterQueuePattern | quote }}
            - name: VIBEY_QUEUE_REAP_POLICY_NAME
              value: {{ .policyName | quote }}
            - name: VIBEY_QUEUE_REAP_POLICY_PRIORITY
              value: {{ .policyPriority | int | quote }}
            - name: VIBEY_QUEUE_REAP_CONSUMER_TIMEOUT_SECONDS
              value: {{ .consumerTimeoutSeconds | int | quote }}
            - name: VIBEY_QUEUE_REAP_DELIVERY_LIMIT
              value: {{ .deliveryLimit | int | quote }}
            {{- end }}
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "blob")) $root.Values.surfaces.garage.enabled }}
            - name: VIBEY_BLOB_URL
              value: {{ include "vibey.surfaceURL" (dict "root" $root "name" "garage" "port" 3900) | quote }}
            - name: VIBEY_BLOB_ACCESS_KEY
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-garage
                  key: access-key
            - name: VIBEY_BLOB_SECRET_KEY
              valueFrom:
                secretKeyRef:
                  name: {{ $fullName }}-garage
                  key: secret-key
            - name: VIBEY_BLOB_REGION
              value: {{ $root.Values.surfaces.garage.region | quote }}
            {{- end }}
            {{- if and (or (eq $only "") (eq $only "siem")) $root.Values.surfaces.wazuh.enabled }}
            - name: VIBEY_SIEM_URL
              value: {{ include "vibey.surfaceURL" (dict "root" $root "name" "wazuh-indexer" "port" 9200) | quote }}
            - name: VIBEY_SIEM_INDEX
              value: "vibey-audit"
            {{- end }}
            {{- end }}
{{- end -}}

{{/*
Whether the chart runs the broker itself: "true", or empty. Both switches must be on:
broker.enabled, and surfaces.rabbitmq.enabled, which switched it off before broker.* existed.
*/}}
{{- define "vibey.brokerEnabled" -}}
{{- if and .Values.broker.enabled .Values.surfaces.rabbitmq.enabled }}true{{ end -}}
{{- end -}}

{{/* A string safe in a URL's userinfo or path segment. urlquery writes a space as "+",
which a URL reads as a plus sign there. */}}
{{- define "vibey.urlescape" -}}
{{- . | toString | urlquery | replace "+" "%20" -}}
{{- end -}}

{{- define "vibey.brokerUserinfo" -}}
{{- printf "%s:%s" (include "vibey.urlescape" .Values.surfaces.rabbitmq.username) (include "vibey.urlescape" .Values.surfaces.rabbitmq.password) -}}
{{- end -}}

{{/*
The Secret and key holding the broker's AMQP URL, as a secretKeyRef body: the chart's own
broker, else broker.existingSecret. Empty when there is neither.
*/}}
{{- define "vibey.brokerAmqpSecretRef" -}}
{{- if include "vibey.brokerEnabled" . -}}
name: {{ include "vibey.fullname" . }}-rabbitmq
key: amqp-url
{{- else if .Values.broker.existingSecret -}}
name: {{ .Values.broker.existingSecret }}
key: {{ .Values.broker.existingSecretUrlKey }}
{{- end -}}
{{- end -}}

{{/*
The operator's rules on the resources it serves, in one place so the
namespaced Role and the cluster-wide ClusterRole can never disagree.
kopf's own bookkeeping first (events so parks and surface changes show up
in `kubectl describe`), then the two custom resources and the Deployments a
VibeySurface names. Deliberately read, create and update only: the operator
reconciles, it does not remove.
*/}}
{{- define "vibey.operatorRules" -}}
- apiGroups: [""]
  resources: [events]
  verbs: [create]
- apiGroups: [vibey.dev]
  resources: [vibeyprojects, vibeyprojects/status, vibeysurfaces, vibeysurfaces/status]
  verbs: [list, watch, get, patch, update]
- apiGroups: [apps]
  resources: [deployments, deployments/status]
  verbs: [get, list, watch]
{{- end -}}

{{/*
The pods that mount the ReadWriteOnce worktrees volume must share a node. Each carries this
label and requires a pod carrying it on its node; the first matches its own term. The
operator's other affinity keys render beside it.
*/}}
{{- define "vibey.worktreesLabel" -}}
vibey.dev/worktrees: {{ .Release.Name }}
{{- end -}}

{{- define "vibey.worktreesAffinity" -}}
{{- if .Values.affinity.podAffinity }}
{{- fail "affinity.podAffinity cannot be combined with testHarness or loopServices: the pods sharing the worktrees volume already require one another" }}
{{- end }}
{{- $term := dict "labelSelector" (dict "matchLabels" (dict "vibey.dev/worktrees" .Release.Name)) "topologyKey" "kubernetes.io/hostname" }}
{{- $affinity := deepCopy .Values.affinity }}
{{- $_ := set $affinity "podAffinity" (dict "requiredDuringSchedulingIgnoredDuringExecution" (list $term)) }}
{{- toYaml $affinity }}
{{- end -}}

{{/*
Non-empty when this loop's pods render. `enabled` is true or false; the sovereign loop also
takes `auto`, on exactly when engines run in service mode against the release's own Ollama
(8.a). The paid loop is declared-only (8.b), so it has no `auto`.
*/}}
{{- define "vibey.loopEnabled" -}}
{{- $enabled := toString (index .root.Values.loopServices .name "enabled") }}
{{- if eq $enabled "auto" }}
{{- if ne .name "sovereignloop" }}
{{- fail (printf "loopServices.%s.enabled is declared-only (8.b): true or false" .name) }}
{{- end }}
{{- if and (eq .root.Values.engines.invocation "service") .root.Values.ollama.enabled }}true{{ end }}
{{- else if eq $enabled "true" }}true
{{- else if ne $enabled "false" }}
{{- fail (printf "loopServices.%s.enabled must be true, false or (sovereignloop only) auto, not %q" .name $enabled) }}
{{- end }}
{{- end -}}

{{- define "vibey.loopsEnabled" -}}
{{- if or (include "vibey.loopEnabled" (dict "root" . "name" "sovereignloop")) (include "vibey.loopEnabled" (dict "root" . "name" "paidloop")) }}true{{ end }}
{{- end -}}

{{/* Non-empty when the worker must share a node with other pods mounting its worktrees. */}}
{{- define "vibey.workerSharesWorktrees" -}}
{{- if and (eq .Values.worker.worktrees.accessMode "ReadWriteOnce") (or .Values.testHarness.enabled (include "vibey.loopsEnabled" .)) }}true{{ end }}
{{- end -}}
