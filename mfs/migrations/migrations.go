// Package migrations embeds the golang-migrate SQL files (SQLite dialect).
// Never edit an applied migration; add a new numbered pair instead.
package migrations

import "embed"

// FS holds every NNNNNN_name.up.sql and .down.sql file in this folder.
//
//go:embed *.sql
var FS embed.FS
