#!/usr/bin/env perl
use strict;
use warnings;
use JSON::PP;
use File::Spec;

sub fail {
    my ($msg) = @_;
    print encode_json({ ok => JSON::PP::false, error => $msg });
    exit 1;
}

my $prj_file = $ARGV[0] or fail("Usage: list_prj.pl <project.prj>");
$prj_file = File::Spec->rel2abs($prj_file);
fail("Project file not found: $prj_file") unless -e $prj_file;

eval {
    require Demeter;
    require Demeter::Data::Prj;
    Demeter->set_mode(screen => 0);

    my $prj = Demeter::Data::Prj->new(file => $prj_file);
    my @records;

    my $i = 0;
    foreach my $group (@{ $prj->entries }) {
        ++$i;
        my $index = $group->[0];
        my %args = $prj->_array($index, 'args');
        push @records, {
            index     => $i,
            label     => $args{label} // "record_$i",
            datatype  => $args{datatype} // '',
            is_xanes  => $args{is_xanes} ? JSON::PP::true : JSON::PP::false,
            not_data  => $args{not_data} ? JSON::PP::true : JSON::PP::false,
        };
    }

    print encode_json({
        ok         => JSON::PP::true,
        prj_file   => $prj_file,
        n_records  => scalar @records,
        records    => \@records,
    });
    exit 0;
};
if ($@) {
    fail("$@");
}