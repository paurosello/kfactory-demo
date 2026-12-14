{{- define "inventory.name" -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "inventory.selectorLabels" -}}
app.kubernetes.io/name: inventory
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{- define "inventory.labels" -}}
{{ include "inventory.selectorLabels" . }}
app.kubernetes.io/version: {{ .Values.image.tag | trunc 63 | quote }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
{{- end -}}
