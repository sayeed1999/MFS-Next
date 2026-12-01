package main

import (
	"context"
	"errors"
	"path/filepath"
	"testing"

	"github.com/golang-migrate/migrate/v4"
)

func TestOpenDBAndMigrateUpDownUp(t *testing.T) {
	ctx := context.Background()
	db, err := openDB(ctx, "file:"+filepath.Join(t.TempDir(), "mfs.db"))
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = db.Close() })

	var fk int
	var journal string
	if err := db.QueryRow(`PRAGMA foreign_keys`).Scan(&fk); err != nil || fk != 1 {
		t.Fatalf("foreign_keys = %d, %v; want 1", fk, err)
	}
	if err := db.QueryRow(`PRAGMA journal_mode`).Scan(&journal); err != nil || journal != "wal" {
		t.Fatalf("journal_mode = %q, %v; want wal", journal, err)
	}

	tables := func() int {
		var n int
		if err := db.QueryRow(`SELECT count(*) FROM sqlite_master WHERE type = 'table'
			AND name IN ('accounts', 'transactions', 'auto_approve_settings')`).Scan(&n); err != nil {
			t.Fatal(err)
		}
		return n
	}

	if err := migrateUp(db); err != nil {
		t.Fatal(err)
	}
	if n := tables(); n != 3 {
		t.Fatalf("after up: %d tables, want 3", n)
	}
	if err := migrateUp(db); err != nil {
		t.Fatalf("second up must be a no-op: %v", err)
	}

	m, err := newMigrator(db)
	if err != nil {
		t.Fatal(err)
	}
	if err := m.Down(); err != nil && !errors.Is(err, migrate.ErrNoChange) {
		t.Fatal(err)
	}
	if n := tables(); n != 0 {
		t.Fatalf("after down: %d tables, want 0", n)
	}

	if err := migrateUp(db); err != nil {
		t.Fatal(err)
	}
	if n := tables(); n != 3 {
		t.Fatalf("after up again: %d tables, want 3", n)
	}
}
