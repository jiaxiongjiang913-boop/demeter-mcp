#!/usr/bin/env perl
use strict;
use warnings;
use JSON::PP;
use File::Path qw(make_path);

my $prj_file   = $ARGV[0] or die "usage: build_artemis_amoo3.pl <prj> <feff.inp> <output.fpj>";
my $feff_inp   = $ARGV[1] or die "usage: build_artemis_amoo3.pl <prj> <feff.inp> <output.fpj>";
my $output_fpj = $ARGV[2] or die "usage: build_artemis_amoo3.pl <prj> <feff.inp> <output.fpj>";

sub fail {
    my ($msg) = @_;
    print encode_json({ ok => JSON::PP::false, error => $msg });
    exit 1;
}

eval {
    require Demeter;
    require Demeter::Atoms;
    require Demeter::Data;
    require Demeter::Data::Prj;
    require Demeter::Feff;
    require Demeter::ScatteringPath;
    require Demeter::GDS;
    require Demeter::Path;
    require Demeter::Fit;
    Demeter->set_mode(screen => 0, plotscreen => 0);

    my $prj  = Demeter::Data::Prj->new(file => $prj_file);
    my $data = $prj->record(1);
    fail("No data in record 1") unless $data;

    $data->set(
        name       => 'a-MoO3',
        fft_kmin   => 2.5,
        fft_kmax   => 13.0,
        fit_k1     => 0,
        fit_k2     => 1,
        fit_k3     => 0,
        bft_rmin   => 1.0,
        bft_rmax   => 2.5,
        fit_do_bkg => 0,
    );

    my $workspace = $ENV{DOTDIR} // ($ENV{APPDATA} . '/demeter');
    $workspace .= '/mcp_feff_workspace';
    make_path($workspace) unless -d $workspace;

    my $feff = Demeter::Feff->new(file => $feff_inp);
    $feff->set(workspace => $workspace, screen => 0);
    $feff->potph->pathfinder;
    my @sp_list = $feff->list_of_paths;
    fail("Need at least 2 Feff paths") unless @sp_list >= 2;

    my @gds = (
        Demeter::GDS->new(gds => 'def',   name => 'amp',      mathexp => '0.90'),
        Demeter::GDS->new(gds => 'guess', name => 'enot',     mathexp => '0'),
        Demeter::GDS->new(gds => 'guess', name => 'cn_short', mathexp => '4'),
        Demeter::GDS->new(gds => 'guess', name => 'cn_long',  mathexp => '2'),
        Demeter::GDS->new(gds => 'guess', name => 'delr_s',   mathexp => '0'),
        Demeter::GDS->new(gds => 'guess', name => 'delr_l',   mathexp => '0'),
        Demeter::GDS->new(gds => 'guess', name => 'sig2_s',   mathexp => '0.005'),
        Demeter::GDS->new(gds => 'guess', name => 'sig2_l',   mathexp => '0.008'),
        Demeter::GDS->new(gds => 'restrain', name => 'res_enot', mathexp => '1000*penalty(enot, -10, 10)'),
    );

    my $path_short = Demeter::Path->new();
    $path_short->set(
        data   => $data,
        sp     => $sp_list[0],
        s02    => 'amp*cn_short/4',
        e0     => 'enot',
        delr   => 'delr_s',
        sigma2 => 'sig2_s',
    );

    my $path_long = Demeter::Path->new();
    $path_long->set(
        data   => $data,
        sp     => $sp_list[1],
        s02    => 'amp*cn_long/2',
        e0     => 'enot',
        delr   => 'delr_l',
        sigma2 => 'sig2_l',
    );

    my $fit = Demeter::Fit->new(
        gds   => \@gds,
        data  => [$data],
        paths => [$path_short, $path_long],
        name  => 'a-MoO3_Artemis_2shell',
    );
    $fit->fit;

    my $parent = $output_fpj;
    $parent =~ s{[\\/][^\\/]+$}{};
    make_path($parent) if $parent && $parent ne $output_fpj;
    $fit->serialize(file => $output_fpj);

    my @gds_out;
    for my $g (@gds) {
        push @gds_out, {
            name  => $g->name,
            type  => $g->gds,
            value => $g->bestfit + 0,
            error => $g->error + 0,
        };
    }

    print encode_json({
        ok         => JSON::PP::true,
        message    => 'Artemis project built and fit completed',
        output_fpj => $output_fpj,
        prj_file   => $prj_file,
        feff_inp   => $feff_inp,
        paths      => [
            { index => 0, reff => $sp_list[0]->fuzzy + 0, degen => $sp_list[0]->n + 0, shell => 'Mo-O short' },
            { index => 1, reff => $sp_list[1]->fuzzy + 0, degen => $sp_list[1]->n + 0, shell => 'Mo-O long' },
        ],
        rfactor    => $data->rfactor + 0,
        happiness  => $fit->happiness + 0,
        gds        => \@gds_out,
        artemis_cmd => "dartemis.bat \"$output_fpj\"",
    });
    exit 0;
};
if ($@) {
    fail("$@");
}