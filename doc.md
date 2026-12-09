# aas-cli - Functional Integration Guide

## Protocol

The application runs as a persistent process communicating through JSON Lines.

* Input: one JSON request per line on stdin.
* Output: one JSON response per line on stdout.
* Diagnostics: stderr.
* Requests are processed sequentially.

Request:

```json
{"id":"1","command":"help","params":{}}
```

Successful response:

```json
{"id":"1","ok":true,"result":{}}
```

Error response:

```json
{"id":"1","ok":false,"error":{"code":"UNKNOWN_COMMAND","message":"Unknown command","details":{}}}
```

## Current commands

| Command | Parameters | Description |
| --- | --- | --- |
| help | {} | Returns available commands |
| exit | {} | Terminates the process |

## Development status

The complete project management API will be documented as its commands are implemented.
