#!/usr/bin/env perl
use strict;
use warnings;
use JSON::PP;
use File::Spec;
use File::Path qw(make_path);
use Cwd qw(abs_path);

sub fail {
    my ($msg) = @_;
    print encode_json({ ok => JSON::PP::false, error => $msg });
    exit 1;
}

my $config_file = $ARGV[0] or fail("Usage: run_fit.pl <config.json>");
fail("Config not found: $config_file") unless -e $config_file;

open my $fh, '<', $config_file or fail("Cannot read config: $!");
local $/;
my $cfg = decode_json(<$fh>);
close $fh;

my $prj_file = $cfg->{prj_file} or fail("prj_file required");
$prj_file = File::Spec->rel2abs($prj_file);
fail("Project not found: $prj_file") unless -e $prj_file;

my $record_index = $cfg->{record_index} // 1;
my $feff_inp     = $cfg->{feff_inp} or fail("feff_inp required");
$feff_inp = File::Spec->rel2abs($feff_inp);
fail("Feff input not found: $feff_inp") unless -e $feff_inp;

eval {
    require Demeter;
    Demeter->set_mode(screen => 0, plotscreen => 0);

    my $prj  = Demeter::Data::Prj->new(file => $prj_file);
    my $data = $prj->record($record_index);
    fail("No data in record $record_index") unless $data;

    $data->set(
        name       => $cfg->{data_name} // $data->name // 'fit_data',
        fft_kmin   => $cfg->{fft_kmin} // 3,
        fft_kmax   => $cfg->{fft_kmax} // 12,
        fit_k1     => 1,
        fit_k2     => ($cfg->{fit_kw} // 2) >= 2 ? 1 : 0,
        fit_k3     => ($cfg->{fit_kw} // 2) >= 3 ? 1 : 0,
        bft_rmin   => $cfg->{bft_rmin} // 1.0,
        bft_rmax   => $cfg->{bft_rmax} // 5.0,
        fit_do_bkg => 0,
    );

    my $workspace = $cfg->{workspace} // File::Spec->catdir(
        $ENV{DOTDIR} // ($ENV{APPDATA} . '/demeter'),
        'mcp_feff_workspace'
    );
    make_path($workspace) unless -d $workspace;

    my $feff = Demeter::Feff->new(file => $feff_inp);
    $feff->set(workspace => $workspace, screen => 0);
    $feff->potph->pathfinder;
    my @sp_list = $feff->list_of_paths;
    fail("No Feff paths generated") unless @sp_list;

    my @path_indices = @{ $cfg->{path_indices} // [0] };
    my @gds_cfg = @{ $cfg->{gds} // [
        { gds => 'guess', name => 'amp',   mathexp => '1'   },
        { gds => 'guess', name => 'enot',  mathexp => '0'   },
        { gds => 'guess', name => 'alpha', mathexp => '0'   },
        { gds => 'guess', name => 'sigma', mathexp => '0.005' },
    ] };

    my @gds;
    for my $g (@gds_cfg) {
        push @gds, Demeter::GDS->new(
            gds      => $g->{gds} // 'guess',
            name     => $g->{name},
            mathexp  => $g->{mathexp} // '0',
        );
    }

    my %pp = %{
        $cfg->{path_params} // {
            s02    => 'amp',
            e0     => 'enot',
            delr   => 'alpha*reff',
            sigma2 => 'sigma',
        }
    };

    my @paths;
    for my $idx (@path_indices) {
        fail("Path index $idx out of range (0..$#sp_list)") if $idx < 0 || $idx > $#sp_list;
        my $path = Demeter::Path->new();
        $path->set(
            data   => $data,
            sp     => $sp_list[$idx],
            s02    => $pp{s02},
            e0     => $pp{e0},
            delr   => $pp{delr},
            sigma2 => $pp{sigma2},
        );
        push @paths, $path;
    }

    my $fit = Demeter::Fit->new(
        gds   => \@gds,
        data  => [$data],
        paths => \@paths,
        name  => $cfg->{fit_name} // 'mcp_fit',
    );

    $fit->fit;

    my @gds_results;
    for my $g (@gds) {
        push @gds_results, {
            name  => $g->name,
            type  => $g->gds,
            value => $g->value + 0,
            error => $g->error + 0,
        };
    }

    my $output_fpj = $cfg->{output_fpj};
    if ($output_fpj) {
        make_path(File::Spec->catdir($output_fpj)) if $output_fpj =~ /[\/\\]$/;
        $fit->serialize(file => $output_fpj) if $fit->can('serialize');
    }

    print encode_json({
        ok        => JSON::PP::true,
        prj_file  => $prj_file,
        record    => $record_index,
        feff_inp  => $feff_inp,
        n_paths   => scalar @paths,
        fom       => $fit->fom + 0,
        happiness => $fit->happiness + 0,
        rfactor   => $data->rfactor + 0,
        gds       => \@gds_results,
        output_fpj => $output_fpj // '',
        fit_folder => $fit->folder // '',
    });
    exit 0;
};
if ($@) {
    fail("$@");
}