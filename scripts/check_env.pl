#!/usr/bin/env perl
use strict;
use warnings;
use JSON::PP;

my $result = { ok => JSON::PP::false, demeter_base => $ENV{DEMETER_BASE} // '', ifeffit_dir => $ENV{IFEFFIT_DIR} // '' };

eval {
    require Demeter;
    Demeter->set_mode(screen => 0, plotscreen => 0);
    $result->{demeter_version} = Demeter->identify;
    $result->{backend} = $ENV{DEMETER_BACKEND} // 'ifeffit';
    $result->{perl_version} = "$]";
    $result->{ok} = JSON::PP::true;
};
if ($@) {
    $result->{error} = "$@";
}

print encode_json($result);
exit($result->{ok} ? 0 : 1);